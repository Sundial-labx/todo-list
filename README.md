# Premium Todo

Multi-user task manager. React + TypeScript frontend, FastAPI backend, Postgres (Supabase) or SQLite.
Each account sees only its own tasks and lists.

## Folder structure

```
premium-todo/
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── seed.py              demo account + sample data
│   ├── app/
│   │   ├── main.py          FastAPI app, error handlers, lifespan
│   │   ├── config.py        app name, CORS origins
│   │   ├── middleware.py    cross-site check, body limit, security headers
│   │   ├── registry.py      shared database and services
│   │   ├── errors.py        errors and their HTTP status
│   │   ├── util.py          timestamps, text clean-up
│   │   ├── db.py            SQLite / Postgres connection wrapper
│   │   ├── database.py      pool, transactions, migrations
│   │   ├── security.py      password hashing, session tokens, input rules
│   │   ├── accounts.py      register, login, sessions
│   │   ├── deps.py          current_user, session cookie
│   │   ├── auth_routes.py   /api/auth/*
│   │   ├── service.py       tasks
│   │   ├── lists.py         lists
│   │   ├── schemas.py       request / response models
│   │   ├── routes.py        /api/tasks, /api/lists, /api/stats, /api/export.csv
│   │   └── export.py        CSV export
│   └── tests/
└── frontend/
    ├── package.json  vite.config.ts  tsconfig.json  index.html
    └── src/
        ├── main.tsx  App.tsx  types.ts
        ├── auth/AuthContext.tsx
        ├── lib/             api.ts, authApi.ts, dates.ts, filter.ts
        ├── styles/          theme.css, auth.css
        ├── hooks/           useTasks, usePrefs, useToday
        └── components/      Auth, Header, StatCards, OverviewTable, Schedule,
                             ListView, Board, Timeline, Toasts, ui
```

## Install and run

Requires Python 3.10+ and Node 18+.

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        
uvicorn app.main:app --reload --port 8000 --env-file .env
```

Tables are created automatically on first start. API docs: http://127.0.0.1:8000/docs

`.env`:

```ini
DATABASE_URL=postgresql://...      
CORS_ORIGINS=http://localhost:5173
COOKIE_SECURE=0                    
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to port 8000.

### Demo account

```powershell
cd backend
python seed.py
```
test account details: 

| Username | Password |

|---|---|
| `testuser1` | `adminuser1` |



### Tests and build

```powershell
cd backend;  pytest -q
cd frontend; npm run build
```

## API

All endpoints are under `/api` and require a signed-in session, except health and the first three auth endpoints.

### Auth

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/api/auth/register` | `{username, password}` | 201, user; signs in |
| POST | `/api/auth/login` | `{username, password}` | 200, user; sets cookie |
| POST | `/api/auth/logout` | | 204 |
| GET | `/api/auth/me` | | 200, user |
| POST | `/api/auth/password` | `{current_password, new_password}` | 204; signs out other devices |
| POST | `/api/auth/logout-all` | | 204 |
| POST | `/api/auth/delete-account` | `{password}` | 204; deletes the account and all its data |

`username` is an email or a plain username (3-64 characters). `password` is 8-128 characters.
Five wrong passwords lock the account for 10 minutes (429).

### Tasks

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/tasks` | list; filters `status` (repeatable), `done`, `q`, `assignee`, `overdue`, `due_from`, `due_to`, `list_id`, `sort`, `limit`, `tz` |
| POST | `/api/tasks` | create `{text, assignee?, due?, status?, list_id?}` |
| GET / PATCH / DELETE | `/api/tasks/{id}` | read / change sent fields (`due: null` clears) / delete |
| POST | `/api/tasks/{id}/toggle` | `{done?}` |
| DELETE | `/api/tasks?scope=completed\|all` | bulk clear |
| GET | `/api/stats?tz=Africa/Lagos` | summary numbers |
| GET | `/api/export.csv` | CSV download |

### Lists

| Method | Path | Purpose |
|---|---|---|
| GET / POST | `/api/lists` | all lists / create `{name}` |
| GET / PATCH / DELETE | `/api/lists/{id}` | read / rename / delete with its items |
| GET / POST | `/api/lists/{id}/items` | items / add `{text}` |

`GET /api/health` is public.

### Errors

`{"detail": "...", "field": "..."}` with status 401 (not signed in or wrong credentials), 403 (cross-site request),
404, 409 (username taken), 413, 422 (invalid), 429 (`Retry-After` header), 503 (database problem).

## Design notes

- Tokens (colours, spacing, radii, motion) are at the top of `frontend/src/styles/theme.css`; change `--accent` to re-theme.
- Phosphor icons only; Inter font bundled locally.
- Optimistic updates with rollback and toast on failure; skeleton loading; keyboard-accessible controls.
- Tab, view, sort and filter choices are remembered in `localStorage`.