import os
from sqlmodel import SQLModel, create_engine

DB_PATH = os.getenv("DB_PATH", "/data/db.sqlite")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
