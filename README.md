

## Folder structure

```
premium-todo/
├── README.md
├── .gitignore
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── seed.py                 demo data:  python seed.py
│   ├── app/
│   │   ├── __init__.py
│   │   ├── service.py          your task_service (SQLite, validation, stats)  + small API-friendly tweaks
│   │   ├── schemas.py          Pydantic request / response models
│   │   ├── routes.py           REST endpoints under /api
│   │   ├── export.py           CSV export (formula-injection safe)
│   │   ├── config.py           CORS / app settings
│   │   └── main.py             FastAPI app, error handlers, lifespan
│   ├── tests/test_api.py       8 pytest tests
│   └── data/                   tasks.db is created here
└── frontend/
    ├── package.json  vite.config.ts  tsconfig.json  index.html
    └── src/
        ├── main.tsx  App.tsx  api.ts  types.ts
        ├── styles/theme.css    all design tokens + styling
        ├── lib/                dates.ts, filter.ts (pure helpers)
        ├── hooks/              useTasks (React Query + optimistic updates), usePrefs, useToday
        └── components/         Header, StatCards, OverviewTable, Schedule, ListView,
                                Board, Timeline, Toasts, ui (Pill, Check, Popover, ...)
```

## Install and run

Requirements: Python 3.10+ and Node 18+.

### 1. Backend (terminal 1)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python seed.py                      # optional demo tasks
uvicorn app.main:app --reload --port 8000
```

API docs: http://127.0.0.1:8000/docs

### 2. Frontend (terminal 2)

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to port 8000, so no CORS setup is needed in development.

### Tests and production build

```powershell
cd backend;  pytest -q
cd frontend; npm run build          # type-checks, then builds to frontend/dist
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/tasks` | list; filters `status` (repeatable), `done`, `q`, `assignee`, `overdue`, `due_from`, `due_to`, `sort` (newest/due/name/status), `limit`, `tz` |
| POST | `/api/tasks` | create `{text, assignee?, due?, status?}` |
| GET/PATCH/DELETE | `/api/tasks/{id}` | read / change only the fields sent (`due: null` clears) / delete |
| POST | `/api/tasks/{id}/toggle` | `{done?: bool}`; untick restores the previous status |
| DELETE | `/api/tasks?scope=completed\|all` | bulk clear |
| GET | `/api/stats?tz=Africa/Lagos` | summary-card numbers, "today" evaluated in the visitor's timezone |
| GET | `/api/export.csv` | CSV download |

Errors come back as `{"detail": "..."}` with 422 (invalid), 404 (unknown id) or 503 (database problem).

## Design notes

- Tokens (colours, spacing, radii, motion) live at the top of `frontend/src/styles/theme.css`; change `--accent` to re-theme.
- No emojis; Phosphor icons only. Inter variable font bundled locally (no CDN).
- Optimistic updates with rollback and toast on failure; skeleton loading; keyboard-accessible controls; `prefers-reduced-motion` respected.
- Tab, view, sort and filter choices are remembered in `localStorage`.
