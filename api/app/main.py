import json
import os
import time
from typing import Any, Optional

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlmodel import Session, select

from .auth import create_access_token, ensure_workspace_admin, ensure_workspace_member, get_current_user, hash_password, require_admin, verify_password
from .db import engine, init_db
from .models import Invocation, Tool, User, Workspace, WorkspaceMember

app = FastAPI()

REQUEST_MAX_BYTES = 1_048_576
RESPONSE_MAX_BYTES = 1_048_576
SNIPPET_MAX_BYTES = 8_192
UPSTREAM_TIMEOUT = 30.0


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    seed_data()


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/v1/auth/login")
def login(payload: dict[str, str]) -> dict[str, Any]:
    email = payload.get("email")
    password = payload.get("password")
    if not email or not password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing credentials")
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == email)).first()
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        token = create_access_token(user)
        return {"token": token, "user": {"id": user.id, "email": user.email, "role": user.role}}


@app.get("/v1/workspaces")
def list_workspaces(user: User = Depends(get_current_user)) -> dict[str, Any]:
    with Session(engine) as session:
        if user.role == "admin":
            workspaces = session.exec(select(Workspace)).all()
        else:
            workspaces = session.exec(
                select(Workspace)
                .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
                .where(WorkspaceMember.user_id == user.id)
            ).all()
        return {"workspaces": [{"id": ws.id, "name": ws.name} for ws in workspaces]}


@app.post("/v1/workspaces")
def create_workspace(
    payload: dict[str, str],
    user: User = Depends(require_admin),
) -> dict[str, Any]:
    name = payload.get("name")
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing name")
    workspace = Workspace(name=name)
    with Session(engine) as session:
        session.add(workspace)
        session.commit()
        session.refresh(workspace)
        session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="admin"))
        session.commit()
    return {"id": workspace.id, "name": workspace.name}


@app.post("/v1/workspaces/{workspace_id}/members")
def add_member(
    workspace_id: str,
    payload: dict[str, str],
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    email = payload.get("email")
    role = payload.get("role", "member")
    if not email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing email")
    with Session(engine) as session:
        ensure_workspace_admin(workspace_id, user, session)
        member = session.exec(select(User).where(User.email == email)).first()
        if not member:
            member = User(email=email, password_hash=hash_password("changeme"), role="user")
            session.add(member)
            session.commit()
            session.refresh(member)
        existing = session.exec(
            select(WorkspaceMember)
            .where(WorkspaceMember.workspace_id == workspace_id)
            .where(WorkspaceMember.user_id == member.id)
        ).first()
        if not existing:
            session.add(WorkspaceMember(workspace_id=workspace_id, user_id=member.id, role=role))
            session.commit()
    return {"ok": True}


@app.get("/v1/workspaces/{workspace_id}/tools")
def list_tools(
    workspace_id: str,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    with Session(engine) as session:
        ensure_workspace_member(workspace_id, user, session)
        tools = session.exec(select(Tool).where(Tool.workspace_id == workspace_id)).all()
        return {
            "tools": [
                {
                    "id": tool.id,
                    "name": tool.name,
                    "upstream_base_url": tool.upstream_base_url,
                    "enabled": tool.enabled,
                    "description": tool.description,
                }
                for tool in tools
            ]
        }


@app.post("/v1/workspaces/{workspace_id}/tools")
def create_tool(
    workspace_id: str,
    payload: dict[str, str],
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    name = payload.get("name")
    upstream_base_url = payload.get("upstream_base_url")
    description = payload.get("description")
    if not name or not upstream_base_url:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing tool fields")
    with Session(engine) as session:
        ensure_workspace_admin(workspace_id, user, session)
        existing = session.exec(
            select(Tool).where(Tool.workspace_id == workspace_id).where(Tool.name == name)
        ).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tool name exists")
        tool = Tool(
            workspace_id=workspace_id,
            name=name,
            upstream_base_url=upstream_base_url,
            description=description,
            created_by=user.id,
        )
        session.add(tool)
        session.commit()
        session.refresh(tool)
        return {"id": tool.id, "name": tool.name}


@app.patch("/v1/tools/{tool_id}")
def update_tool(
    tool_id: str,
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    with Session(engine) as session:
        tool = session.exec(select(Tool).where(Tool.id == tool_id)).first()
        if not tool:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
        ensure_workspace_admin(tool.workspace_id, user, session)
        for field in ["name", "upstream_base_url", "description", "enabled"]:
            if field in payload:
                setattr(tool, field, payload[field])
        session.add(tool)
        session.commit()
        session.refresh(tool)
        return {
            "id": tool.id,
            "name": tool.name,
            "upstream_base_url": tool.upstream_base_url,
            "enabled": tool.enabled,
            "description": tool.description,
        }


@app.post("/v1/tools/{tool_id}/test")
def test_tool(tool_id: str, user: User = Depends(get_current_user)) -> dict[str, Any]:
    with Session(engine) as session:
        tool = session.exec(select(Tool).where(Tool.id == tool_id)).first()
        if not tool:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
        ensure_workspace_member(tool.workspace_id, user, session)

    url = tool.upstream_base_url.rstrip("/") + "/tools/list"
    try:
        with httpx.Client(timeout=UPSTREAM_TIMEOUT) as client:
            response = client.get(url)
            if response.status_code >= 400:
                response = client.post(url, json={})
        payload = safe_json(response)
        return {"ok": response.status_code == 200, "upstream_status": response.status_code, "payload": payload}
    except httpx.HTTPError as exc:
        return {"ok": False, "error": str(exc), "upstream_status": 0}


@app.post("/v1/gateway/invoke")
async def gateway_invoke(request: Request, user: User = Depends(get_current_user)):
    body = await request.body()
    if len(body) > REQUEST_MAX_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Request too large")

    try:
        payload = json.loads(body.decode() or "{}")
    except json.JSONDecodeError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON")

    workspace_id = payload.get("workspace_id")
    tool_name = payload.get("tool_name")
    upstream_path = payload.get("upstream_path")
    proxy_payload = payload.get("payload", {})

    if not workspace_id or not tool_name or not upstream_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing fields")

    tool_id: Optional[str] = None
    with Session(engine) as session:
        ensure_workspace_member(workspace_id, user, session)
        tool = session.exec(
            select(Tool)
            .where(Tool.workspace_id == workspace_id)
            .where(Tool.name == tool_name)
        ).first()
        if not tool:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tool not found")
        if not tool.enabled:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tool disabled")
        tool_id = tool.id

    url = tool.upstream_base_url.rstrip("/") + upstream_path
    headers = {
        "Content-Type": "application/json",
        "X-Gateway-User-Id": user.id,
        "X-Gateway-Workspace-Id": workspace_id,
        "X-Gateway-Tool-Id": tool.id,
    }

    start = time.perf_counter()
    response_status = 0
    response_bytes = 0
    error: Optional[str] = None
    response_snippet: Optional[str] = None
    response_content: Optional[bytes] = None

    try:
        with httpx.Client(timeout=UPSTREAM_TIMEOUT) as client:
            upstream_response = client.post(url, json=proxy_payload, headers=headers)
            response_status = upstream_response.status_code
            response_content = upstream_response.content
            response_bytes = len(response_content)
            if response_bytes > RESPONSE_MAX_BYTES:
                error = "response too large"
    except httpx.HTTPError as exc:
        error = str(exc)
    finally:
        latency_ms = int((time.perf_counter() - start) * 1000)

        if response_content is not None:
            response_snippet = response_content[:SNIPPET_MAX_BYTES].decode(errors="replace")
        if tool_id:
            with Session(engine) as session:
                invocation = Invocation(
                    workspace_id=workspace_id,
                    user_id=user.id,
                    tool_id=tool_id,
                    upstream_path=upstream_path,
                    request_bytes=len(body),
                    response_status=response_status or 500,
                    response_bytes=response_bytes,
                    latency_ms=latency_ms,
                    error=error,
                    response_snippet=response_snippet,
                )
                session.add(invocation)
                session.commit()

    if error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=error)

    if response_content is None:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Upstream error")

    if response_bytes > RESPONSE_MAX_BYTES:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="response too large")

    try:
        parsed = json.loads(response_content.decode())
        return JSONResponse(status_code=response_status, content=parsed)
    except Exception:
        return PlainTextResponse(status_code=response_status, content=response_content.decode(errors="replace"), media_type="text/plain")


@app.get("/v1/workspaces/{workspace_id}/invocations")
def list_invocations(
    workspace_id: str,
    limit: int = 50,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    with Session(engine) as session:
        ensure_workspace_member(workspace_id, user, session)
        invocations = session.exec(
            select(Invocation, Tool)
            .join(Tool, Tool.id == Invocation.tool_id)
            .where(Invocation.workspace_id == workspace_id)
            .order_by(Invocation.created_at.desc())
            .limit(limit)
        ).all()
        result = []
        for invocation, tool in invocations:
            result.append(
                {
                    "id": invocation.id,
                    "created_at": invocation.created_at.isoformat(),
                    "tool_name": tool.name,
                    "upstream_path": invocation.upstream_path,
                    "response_status": invocation.response_status,
                    "latency_ms": invocation.latency_ms,
                    "error": invocation.error,
                    "response_snippet": invocation.response_snippet,
                }
            )
        return {"invocations": result}


def safe_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except Exception:
        return response.text


def seed_data() -> None:
    admin_email = os.getenv("ADMIN_EMAIL", "admin@example.com")
    admin_password = os.getenv("ADMIN_PASSWORD", "admin123")
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == admin_email)).first()
        if not user:
            user = User(email=admin_email, password_hash=hash_password(admin_password), role="admin")
            session.add(user)
            session.commit()
            session.refresh(user)
        workspace = session.exec(select(Workspace).where(Workspace.name == "Default")).first()
        if not workspace:
            workspace = Workspace(name="Default")
            session.add(workspace)
            session.commit()
            session.refresh(workspace)
        membership = session.exec(
            select(WorkspaceMember)
            .where(WorkspaceMember.workspace_id == workspace.id)
            .where(WorkspaceMember.user_id == user.id)
        ).first()
        if not membership:
            session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="admin"))
            session.commit()
