# MCP Rollout Kit V1

Hosted MCP gateway with a tool catalog, workspace access control, and run tracing.

## Quickstart

```bash
cp .env.example .env

docker-compose up --build
```

Open the UI at http://localhost:3000 and login with the seeded admin:

- Email: `admin@example.com`
- Password: `admin123`

## Environment variables

- `JWT_SECRET` (required for production)
- `ADMIN_EMAIL` (defaults to `admin@example.com`)
- `ADMIN_PASSWORD` (defaults to `admin123`)
- `API_BASE_URL` (for the web UI)

## Demo upstream MCP server

Run a tiny mock upstream server that responds to MCP list/call:

```bash
python - <<'PY'
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn

app = FastAPI()

@app.get('/tools/list')
@app.post('/tools/list')
def tools_list():
    return {"tools": [{"name": "demo_tool", "description": "Mock tool"}]}

@app.post('/tools/call')
def tools_call(payload: dict):
    return JSONResponse({"ok": True, "echo": payload})

uvicorn.run(app, host='0.0.0.0', port=7331)
PY
```

Then register the tool in the UI with `http://localhost:7331` as the upstream base URL.

## Curl examples

### Login

```bash
curl -sX POST http://localhost:8000/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"admin123"}'
```

### Add tool

```bash
curl -sX POST http://localhost:8000/v1/workspaces/<workspace_id>/tools \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <JWT>' \
  -d '{"name":"demo_tool","upstream_base_url":"http://localhost:7331","description":"Demo"}'
```

### Test tool

```bash
curl -sX POST http://localhost:8000/v1/tools/<tool_id>/test \
  -H 'Authorization: Bearer <JWT>'
```

### Invoke tool

```bash
curl -sX POST http://localhost:8000/v1/gateway/invoke \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <JWT>' \
  -d '{"workspace_id":"<workspace_id>","tool_name":"demo_tool","upstream_path":"/tools/call","payload":{"name":"query","arguments":{"q":"hello"}}}'
```

### List invocations

```bash
curl -s "http://localhost:8000/v1/workspaces/<workspace_id>/invocations?limit=50" \
  -H 'Authorization: Bearer <JWT>'
```

## Known limitations

- Upstream responses are buffered in memory before size checks.
- Workspace member creation via API uses a default `changeme` password for new users.
