from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

import main


class SmpTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = main.DATABASE_PATH
        main.DATABASE_PATH = Path(self.temp_dir.name) / "test_checkins.db"
        main.initialize_database()
        self.client = TestClient(main.app)

    def tearDown(self) -> None:
        main.DATABASE_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_pages_and_health_endpoints(self) -> None:
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/weekly").status_code, 200)
        self.assertEqual(self.client.get("/day39.js").status_code, 200)
        self.assertEqual(self.client.get("/weekly.js").status_code, 200)

    def test_one_checkin_per_user_per_day(self) -> None:
        payload = {
            "name": "Alex",
            "sleep": 7.5,
            "water": 8,
            "steps": 10500,
            "checkin_date": "2026-12-03",
        }
        first = self.client.post("/api/checkins", json=payload)
        self.assertEqual(first.status_code, 201)
        stored = first.json()["stored"]
        self.assertTrue(stored["hit_goal"])
        self.assertEqual(stored["checkin_date"], "2026-12-03")

        # Duplicate on same day (with different casing & whitespace) must be rejected.
        duplicate = self.client.post(
            "/api/checkins",
            json={**payload, "name": "  alex  ", "steps": 5000},
        )
        self.assertEqual(duplicate.status_code, 409)

        # Different user on the same day is allowed.
        other_user = self.client.post(
            "/api/checkins",
            json={**payload, "name": "Jordan", "steps": 6000},
        )
        self.assertEqual(other_user.status_code, 201)
        self.assertFalse(other_user.json()["stored"]["hit_goal"])

        # Same user on a different day is allowed.
        next_day = self.client.post(
            "/api/checkins",
            json={**payload, "checkin_date": "2026-12-04"},
        )
        self.assertEqual(next_day.status_code, 201)

    def test_today_status_endpoint(self) -> None:
        before = self.client.get(
            "/api/checkins/today",
            params={"name": "Alex", "checkin_date": "2026-12-03"},
        )
        self.assertEqual(before.status_code, 200)
        self.assertFalse(before.json()["logged"])
        self.assertIsNone(before.json()["checkin"])

        self.client.post(
            "/api/checkins",
            json={
                "name": "Alex",
                "sleep": 8.0,
                "water": 9,
                "steps": 11000,
                "checkin_date": "2026-12-03",
            },
        )

        after = self.client.get(
            "/api/checkins/today",
            params={"name": "alex", "checkin_date": "2026-12-03"},
        )
        self.assertEqual(after.status_code, 200)
        self.assertTrue(after.json()["logged"])
        self.assertEqual(after.json()["checkin"]["steps"], 11000)

    def test_weekly_summary_and_leaderboard(self) -> None:
        entries = [
            {"name": "Alex", "sleep": 7.0, "water": 8, "steps": 10000, "checkin_date": "2026-11-30"},
            {"name": "Alex", "sleep": 8.0, "water": 10, "steps": 6000, "checkin_date": "2026-12-02"},
            {"name": "Alex", "sleep": 7.5, "water": 9, "steps": 12000, "checkin_date": "2026-12-03"},
            {"name": "Jordan", "sleep": 6.5, "water": 6, "steps": 10500, "checkin_date": "2026-12-03"},
            # Prior week entry should not be counted in 2026-11-30..2026-12-06.
            {"name": "Alex", "sleep": 9.0, "water": 7, "steps": 15000, "checkin_date": "2026-11-29"},
        ]
        for entry in entries:
            resp = self.client.post("/api/checkins", json=entry)
            self.assertEqual(resp.status_code, 201)

        weekly = self.client.get(
            "/api/weekly",
            params={"name": "Alex", "week_start": "2026-12-03"},
        )
        self.assertEqual(weekly.status_code, 200)
        data = weekly.json()

        self.assertEqual(data["week_start"], "2026-11-30")
        self.assertEqual(data["week_end"], "2026-12-06")
        self.assertEqual(len(data["days"]), 7)
        self.assertEqual(data["summary"]["days_logged"], 3)
        self.assertEqual(data["summary"]["goal_hits"], 2)
        self.assertEqual(data["summary"]["total_steps"], 28000)
        self.assertEqual(data["summary"]["avg_steps"], 9333)
        self.assertEqual(data["summary"]["avg_sleep"], 7.5)
        self.assertEqual(data["summary"]["avg_water"], 9.0)
        self.assertEqual(len(data["leaderboard"]), 2)
        self.assertEqual(data["leaderboard"][0]["name"], "Alex")

    def test_legacy_database_migration(self) -> None:
        legacy_db = Path(self.temp_dir.name) / "legacy.db"
        with closing(sqlite3.connect(legacy_db)) as conn:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE checkins (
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
                conn.execute(
                    """
                    INSERT INTO checkins (name, sleep, water, steps, hit_goal, created_at)
                    VALUES ('Owen', 7.5, 8, 10200, 1, '2026-12-01 08:30:00')
                    """
                )

        main.DATABASE_PATH = legacy_db
        main.initialize_database()

        resp = self.client.get("/api/checkins")
        self.assertEqual(resp.status_code, 200)
        rows = resp.json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["checkin_date"], "2026-12-01")


if __name__ == "__main__":
    unittest.main()
