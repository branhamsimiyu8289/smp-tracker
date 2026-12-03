# SMP Tracker

A FastAPI and browser application for recording daily wellness check-ins (once per user per day) and tracking weekly Self Mastery Program (SMP) progress toward a 10,000-step goal.

The frontend and API are served together from one deployment. Check-ins are persisted in SQLite.

## Live deployment

<https://smp-tracker-ulk6.onrender.com/>

## Features

- **Daily Check-In (`/`)**: Log sleep, water intake, and steps once per user per day. Duplicate submissions for the same user on the same date are rejected with HTTP `409 Conflict`.
- **Weekly SMP Tracker (`/weekly`)**: Track a 7-day (Monday–Sunday) Self Mastery Program view with weekly completion rate, 10K step goal hits, total/average steps, sleep and hydration averages, week navigation, and a weekly participant overview.

## Local development

Requirements: Python 3.10 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000/` for Daily Check-In or `http://127.0.0.1:8000/weekly` for the Weekly SMP Tracker.

API documentation is available at `/docs`. The health endpoint is `/health`.

### Run tests

```powershell
python -m unittest test_main.py -v
```

## Deploy to Render

1. Push this project to a GitHub repository.
2. In Render, select **New > Blueprint** and choose the repository.
3. Render will read `render.yaml`, install `requirements.txt`, start Uvicorn, and monitor `/health`.

The default SQLite database is stored in `checkins.db`. Render's free filesystem is ephemeral, so records may be lost on deploy or restart. For durable storage on Render, attach a persistent disk and configure:

```text
DATABASE_PATH=/var/data/checkins.db
```

The persistent-disk mount and environment variable must be configured in the Render service settings.

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `PORT` | HTTP port supplied by Render | Uvicorn command uses `$PORT` |
| `DATABASE_PATH` | SQLite database file | `checkins.db` in the project directory |
| `ALLOWED_ORIGINS` | Optional comma-separated CORS origins | No cross-origin origins |

When the frontend and API share a Render hostname, no CORS configuration is required.

## API

`GET /health`

Returns service status.

`GET /api/checkins?limit=100`

Returns up to 100 recent check-ins.

`GET /api/checkins/today?name=Alex&checkin_date=2026-12-03`

Checks whether a participant has already logged activities for the given date (defaults to today).

`POST /api/checkins`

Example:

```json
{
  "name": "Alex",
  "sleep": 7.5,
  "water": 8,
  "steps": 10500,
  "checkin_date": "2026-12-03"
}
```

The API validates value ranges, enforces one check-in per user per day (`409 Conflict` on duplicate), and returns `hit_goal: true` when steps are at least 10,000.

`GET /api/weekly?name=Alex&week_start=2026-11-30`

Returns the Monday–Sunday weekly summary, 7-day breakdown, and participant leaderboard for the week containing `week_start`.

## Project structure

```text
smp-tracker/
├── smpdailycheckinform.html
├── day39.js
├── weekly.html
├── weekly.js
├── main.py
├── test_main.py
├── requirements.txt
├── render.yaml
├── Procfile
├── README.md
└── .gitignore
```
