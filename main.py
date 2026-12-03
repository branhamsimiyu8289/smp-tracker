from contextlib import contextmanager
from datetime import date, timedelta
import os
import sqlite3
from pathlib import Path
from typing import Iterator
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "checkins.db"))
DAILY_STEP_GOAL = 10_000


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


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
                checkin_date TEXT NOT NULL DEFAULT (date('now')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(checkins)").fetchall()
        }
        if "checkin_date" not in columns:
            connection.execute("ALTER TABLE checkins ADD COLUMN checkin_date TEXT")
            connection.execute(
                """
                UPDATE checkins
                SET checkin_date = substr(created_at, 1, 10)
                WHERE checkin_date IS NULL
                """
            )

        try:
            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_checkins_name_date
                ON checkins (LOWER(TRIM(name)), checkin_date)
                """
            )
        except sqlite3.IntegrityError:
            # Existing databases created before daily limits may contain duplicates.
            pass


app = FastAPI(
    title="SMP Daily Check-In",
    description="Daily wellness check-in and weekly Self Mastery Program tracker API",
    version="1.1.0",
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
    checkin_date: date | None = None

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value


def serialize_checkin(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "sleep": row["sleep"],
        "water": row["water"],
        "steps": row["steps"],
        "hit_goal": bool(row["hit_goal"]),
        "checkin_date": row["checkin_date"],
        "created_at": row["created_at"],
    }


def get_week_bounds(anchor_date: date | None) -> tuple[date, date]:
    target = anchor_date or date.today()
    monday = target - timedelta(days=target.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


initialize_database()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(BASE_DIR / "smpdailycheckinform.html")


@app.get("/weekly", include_in_schema=False)
def weekly_page() -> FileResponse:
    return FileResponse(BASE_DIR / "weekly.html")


@app.get("/day39.js", include_in_schema=False)
def browser_script() -> FileResponse:
    return FileResponse(BASE_DIR / "day39.js", media_type="application/javascript")


@app.get("/weekly.js", include_in_schema=False)
def weekly_script() -> FileResponse:
    return FileResponse(BASE_DIR / "weekly.js", media_type="application/javascript")


@app.get("/api/checkins")
def get_checkins(limit: int = Query(default=100, ge=1, le=1000)) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, name, sleep, water, steps, hit_goal, checkin_date, created_at
            FROM checkins
            ORDER BY checkin_date DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [serialize_checkin(row) for row in rows]


@app.get("/api/checkins/today")
def get_today_checkin(
    name: str = Query(min_length=1, max_length=100),
    checkin_date: date | None = Query(default=None),
) -> dict:
    clean_name = name.strip()
    if not clean_name:
        raise HTTPException(status_code=422, detail="name must not be blank")

    target_date = (checkin_date or date.today()).isoformat()
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, name, sleep, water, steps, hit_goal, checkin_date, created_at
            FROM checkins
            WHERE LOWER(TRIM(name)) = LOWER(?) AND checkin_date = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (clean_name, target_date),
        ).fetchone()

    return {
        "logged": row is not None,
        "checkin_date": target_date,
        "checkin": serialize_checkin(row) if row else None,
    }


@app.post("/api/checkins", status_code=201)
def add_checkin(data: CheckIn) -> dict:
    target_date = (data.checkin_date or date.today()).isoformat()
    entry = data.model_dump()
    entry["checkin_date"] = target_date
    entry["hit_goal"] = data.steps >= DAILY_STEP_GOAL

    with get_connection() as connection:
        existing = connection.execute(
            """
            SELECT id
            FROM checkins
            WHERE LOWER(TRIM(name)) = LOWER(?) AND checkin_date = ?
            LIMIT 1
            """,
            (entry["name"], target_date),
        ).fetchone()
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{entry['name']} has already logged activities for {target_date}. "
                    "Only one check-in per day is allowed."
                ),
            )

        try:
            cursor = connection.execute(
                """
                INSERT INTO checkins (name, sleep, water, steps, hit_goal, checkin_date)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["name"],
                    entry["sleep"],
                    entry["water"],
                    entry["steps"],
                    int(entry["hit_goal"]),
                    target_date,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{entry['name']} has already logged activities for {target_date}. "
                    "Only one check-in per day is allowed."
                ),
            ) from exc

        entry["id"] = cursor.lastrowid
        row = connection.execute(
            "SELECT created_at FROM checkins WHERE id = ?",
            (entry["id"],),
        ).fetchone()

    entry["created_at"] = row["created_at"] if row else None
    return {"success": True, "stored": entry}


@app.get("/api/weekly")
def get_weekly_summary(
    name: str | None = Query(default=None, max_length=100),
    week_start: date | None = Query(default=None),
) -> dict:
    monday, sunday = get_week_bounds(week_start)
    monday_iso = monday.isoformat()
    sunday_iso = sunday.isoformat()

    with get_connection() as connection:
        participant_rows = connection.execute(
            """
            SELECT name
            FROM checkins
            GROUP BY LOWER(TRIM(name))
            ORDER BY MAX(id) DESC
            """
        ).fetchall()
        participants = [row["name"] for row in participant_rows]

        requested_name = name.strip() if name else ""
        selected_name = requested_name or (participants[0] if participants else None)

        week_rows = connection.execute(
            """
            SELECT id, name, sleep, water, steps, hit_goal, checkin_date, created_at
            FROM checkins
            WHERE checkin_date BETWEEN ? AND ?
            ORDER BY checkin_date ASC, id DESC
            """,
            (monday_iso, sunday_iso),
        ).fetchall()

    selected_by_date: dict[str, dict] = {}
    leaderboard_map: dict[str, dict] = {}

    for row in week_rows:
        item = serialize_checkin(row)
        key = item["name"].strip().lower()
        if key not in leaderboard_map:
            leaderboard_map[key] = {
                "name": item["name"],
                "days_logged": 0,
                "goal_hits": 0,
                "total_steps": 0,
                "total_sleep": 0.0,
                "total_water": 0,
                "_dates": set(),
            }

        board_entry = leaderboard_map[key]
        if item["checkin_date"] not in board_entry["_dates"]:
            board_entry["_dates"].add(item["checkin_date"])
            board_entry["days_logged"] += 1
            board_entry["goal_hits"] += int(item["hit_goal"])
            board_entry["total_steps"] += item["steps"]
            board_entry["total_sleep"] += item["sleep"]
            board_entry["total_water"] += item["water"]

        if selected_name and key == selected_name.lower():
            # Rows are ordered by id DESC within the same date, so keep the latest if legacy duplicates exist.
            selected_by_date.setdefault(item["checkin_date"], item)
            selected_name = item["name"]

    days = []
    logged_items = []
    for offset in range(7):
        current_day = monday + timedelta(days=offset)
        day_iso = current_day.isoformat()
        entry = selected_by_date.get(day_iso)
        if entry:
            logged_items.append(entry)
        days.append(
            {
                "date": day_iso,
                "day_name": current_day.strftime("%a"),
                "logged": entry is not None,
                "sleep": entry["sleep"] if entry else None,
                "water": entry["water"] if entry else None,
                "steps": entry["steps"] if entry else None,
                "hit_goal": entry["hit_goal"] if entry else False,
                "created_at": entry["created_at"] if entry else None,
            }
        )

    days_logged = len(logged_items)
    total_steps = sum(item["steps"] for item in logged_items)
    goal_hits = sum(1 for item in logged_items if item["hit_goal"])
    summary = {
        "days_logged": days_logged,
        "days_in_week": 7,
        "completion_rate": round((days_logged / 7) * 100, 1),
        "goal_hits": goal_hits,
        "total_steps": total_steps,
        "avg_steps": round(total_steps / days_logged) if days_logged else 0,
        "avg_sleep": round(sum(item["sleep"] for item in logged_items) / days_logged, 1)
        if days_logged
        else 0.0,
        "avg_water": round(sum(item["water"] for item in logged_items) / days_logged, 1)
        if days_logged
        else 0.0,
    }

    leaderboard = []
    for entry in leaderboard_map.values():
        count = entry["days_logged"]
        leaderboard.append(
            {
                "name": entry["name"],
                "days_logged": count,
                "goal_hits": entry["goal_hits"],
                "total_steps": entry["total_steps"],
                "avg_sleep": round(entry["total_sleep"] / count, 1) if count else 0.0,
                "avg_water": round(entry["total_water"] / count, 1) if count else 0.0,
            }
        )
    leaderboard.sort(key=lambda item: (item["days_logged"], item["goal_hits"], item["total_steps"]), reverse=True)

    return {
        "week_start": monday_iso,
        "week_end": sunday_iso,
        "step_goal": DAILY_STEP_GOAL,
        "participants": participants,
        "selected_name": selected_name,
        "summary": summary,
        "days": days,
        "leaderboard": leaderboard,
    }
