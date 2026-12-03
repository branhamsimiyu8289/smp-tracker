import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "checkins.db"))


def get_connection() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                sleep REAL NOT NULL,
                water INTEGER NOT NULL,
                steps INTEGER NOT NULL,
                hit_goal INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


app = FastAPI(
    title="SMP Daily Check-In",
    description="Daily wellness check-in API",
    version="1.0.0",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


class CheckIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    sleep: float = Field(ge=0, le=24)
    water: int = Field(ge=0, le=100)
    steps: int = Field(ge=0, le=1_000_000)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value


initialize_database()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(BASE_DIR / "smpdailycheckinform.html")


@app.get("/day39.js", include_in_schema=False)
def browser_script() -> FileResponse:
    return FileResponse(BASE_DIR / "day39.js", media_type="application/javascript")


@app.get("/api/checkins")
def get_checkins(limit: int = Query(default=100, ge=1, le=1000)) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, name, sleep, water, steps, hit_goal, created_at
            FROM checkins
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "sleep": row["sleep"],
            "water": row["water"],
            "steps": row["steps"],
            "hit_goal": bool(row["hit_goal"]),
            "created_at": row["created_at"],
        }
        for row in rows
    ]


@app.post("/api/checkins", status_code=201)
def add_checkin(data: CheckIn) -> dict:
    entry = data.model_dump()
    entry["hit_goal"] = data.steps >= 10_000

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO checkins (name, sleep, water, steps, hit_goal)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                entry["name"],
                entry["sleep"],
                entry["water"],
                entry["steps"],
                int(entry["hit_goal"]),
            ),
        )
        entry["id"] = cursor.lastrowid

    with get_connection() as connection:
        row = connection.execute(
            "SELECT created_at FROM checkins WHERE id = ?",
            (entry["id"],),
        ).fetchone()
    entry["created_at"] = row["created_at"] if row else None
    return {"success": True, "stored": entry}
