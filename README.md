# SMP Tracker

SMP Tracker is a FastAPI and browser-based wellness application for recording daily self-mastery activities and monitoring weekly progress toward a 10,000-step target.

The application combines a responsive frontend with a REST API and SQLite persistence, allowing users to submit one daily check-in and review weekly performance without a separate backend deployment.

## Live Application

Visit the deployed application: [https://smp-tracker-ulk6.onrender.com/](https://smp-tracker-ulk6.onrender.com/)

## Key Features

- **Daily Check-In** — Record sleep duration, water intake, and steps once per participant each day.
- **Duplicate Protection** — Prevents multiple submissions for the same participant and date with an HTTP `409 Conflict` response.
- **Weekly Dashboard** — Displays a Monday-to-Sunday summary, including completion rate and 10,000-step goal achievements.
- **Progress Analytics** — Calculates weekly totals and averages for steps, sleep, and hydration.
- **Participant Leaderboard** — Ranks participants based on weekly step totals and goal completion.
- **Interactive API** — Includes automatically generated Swagger documentation at `/docs`.
- **Health Monitoring** — Provides a lightweight `/health` endpoint for deployment checks.

## Technology Stack

- Python 3.10+
- FastAPI
- Uvicorn
- SQLite
- HTML, CSS, and JavaScript
- Render deployment

## Getting Started

### Prerequisites

- Python 3.10 or later
- `pip`
- A virtual-environment tool (recommended)

### Installation

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Run Locally

```powershell
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Open:

- Daily Check-In: `http://127.0.0.1:8000/`
- Weekly SMP Tracker: `http://127.0.0.1:8000/weekly`
- API Documentation: `http://127.0.0.1:8000/docs`
- Health Status: `http://127.0.0.1:8000/health`

### Run Tests

```powershell
python -m unittest test_main.py -v
```

## REST API

### Health Check

```http
GET /health
```

Returns the service status.

### Retrieve Check-ins

```http
GET /api/checkins?limit=100
```

Returns up to 100 recent check-ins.

### Check Today's Submission

```http
GET /api/checkins/today?name=Alex&checkin_date=2026-12-03
```

Checks whether a participant has already submitted activities for the specified date. The date defaults to the current date when omitted.

### Create a Check-in

```http
POST /api/checkins
Content-Type: application/json
```

```json
{
  "name": "Alex",
  "sleep": 7.5,
  "water": 8,
  "steps": 10500,
  "checkin_date": "2026-12-03"
}
```

The API validates input ranges and enforces one check-in per participant per date. A successful submission receives `hit_goal: true` when steps are 10,000 or greater.

### Retrieve Weekly Progress

```http
GET /api/weekly?name=Alex&week_start=2026-11-30
```

Returns the Monday-to-Sunday summary, seven-day activity breakdown, and participant leaderboard for the requested week.

## Configuration

| Variable | Description | Default |
| --- | --- | --- |
| `PORT` | HTTP port supplied by the hosting environment | Uvicorn command uses `$PORT` |
| `DATABASE_PATH` | SQLite database file location | `checkins.db` |
| `ALLOWED_ORIGINS` | Optional comma-separated CORS origins | No cross-origin origins |

When the frontend and API use the same hostname, CORS configuration is not required.

## Database and Render Storage

The application stores records in `checkins.db` by default.

Render's free filesystem is ephemeral: database records may be removed during deployment or service restart. For persistent storage on Render:

1. Attach a persistent disk to the web service.
2. Configure a mount path, such as `/var/data`.
3. Set the environment variable:

```text
DATABASE_PATH=/var/data/checkins.db
```

4. Deploy the service again and verify that the health endpoint remains available.

## Deployment

The repository includes `render.yaml` and `Procfile` deployment configuration.

1. Push the project to GitHub.
2. Create a new Render Blueprint.
3. Select this repository.
4. Allow Render to install `requirements.txt` and start Uvicorn.
5. Configure a persistent disk if durable data storage is required.

## Project Structure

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

## Author

**Branham Simiyu**  
GitHub: [@branhamsimiyu8289](https://github.com/branhamsimiyu8289)

## License

License information has not yet been specified for this project.
