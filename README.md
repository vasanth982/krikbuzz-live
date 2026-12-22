# Krikbuzz Live

A real-time full-stack cricket match centre with automatic ball-by-ball simulation, WebSocket live broadcasting with reconnect replay, over-by-over predictions & leaderboard, AI-moderated fan chat, and grounded Google Gemini AI insights.

---

## Features Implemented

### Core / Mandatory
- **Live Cricket Scoreboard & Commentary (`/`)** — Real-time dark-mode broadcast UI showing team badges, current innings, runs/wickets, overs (`5.4` format), CRR, RRR & chase target (2nd innings), batters at the crease, current bowler, last 6 deliveries, recent key events, batting/bowling scorecards, and live ball-by-ball commentary.
- **Automatic Demo Match Simulator (`demo`)** — Runs continuously in FastAPI's background lifecycle (~1 ball every 3s), survives client disconnects, persists every delivery with strictly increasing `seq`, handles extras (wides, no-balls, byes, leg-byes), wickets, strike rotation, innings transitions, and loops forever across match cycles.
- **Reliable WebSockets + Replay (`/ws?matchId=demo&since=<seq>`)** — Race-free 3-phase replay and live delivery with per-match lock, non-blocking per-client writer queues, automatic exponential-backoff reconnect, and sequence deduplication.
- **Authentication & RBAC** — JWT Bearer authentication, bcrypt password hashing (12 rounds), public signup always assigned `fan` role, protected profile & admin routes, secure admin initialization via env vars or CLI.
- **Over-by-Over Predictions & Leaderboard** — `0-5`, `6-10`, and `11+` run buckets, persistent `match_cycle` scoping with DB uniqueness constraint `(user_id, match_id, match_cycle, innings, over_number)`, automatic idempotent migration for pre-existing DBs, automatic lock once an over starts, cycle-isolated transactional scoring (`10` exact / `3` adjacent / `0` miss), and live auto-updating leaderboard with deterministic tie-breaking (`total_points DESC, exact_predictions DESC, accuracy DESC, username ASC, user_id ASC`).
- **Real-Time Fan Chat & Moderation** — Persistent match chat room, live WS delivery, rate limiting (`5 messages / 10s` -> `HTTP 429`), input validation, deterministic local moderation fallback + optional Gemini AI moderation (`HTTP 422` with user-visible feedback).
- **AI Commentary & Ask the Match** — Uses the official `google-genai` SDK when `GEMINI_API_KEY` is configured. Non-blocking async commentary enrichment never delays live WebSocket balls. Grounded Ask the Match engine pulls structured facts from the DB, prevents prompt injection/hallucinations, refuses unavailable/out-of-scope questions, and degrades gracefully with deterministic local fallbacks when no API key is set.
- **Admin Dashboard (`/admin`)** — Backend-protected overview of match state, simulator status & safe controls (`step`, `pause`, `resume`, `reset`), registered users, connected WS clients, delivery counts, and chat moderation log.
- **Optional Redis Pub/Sub Scalability** — `REDIS_URL`-driven multi-instance broadcast bridge (`app/services/pubsub.py`) with automatic local fallback when Redis is absent.

### Bonus Features Included
- **Wicket Notifications** — Prominent animated in-app wicket broadcast banner + toast alert + scoreboard flash on every wicket event.
- **PWA & Offline Stale Cache** — Installable manifest (`public/manifest.webmanifest`), custom cricket SVG icon, service worker caching the app shell (`public/sw.js`), and `localStorage` caching of the last scorecard with a clear `STALE` offline banner.
- **Innings Summary Highlights** — Automatically generates 3 factual highlights when an innings concludes (optionally polished by Gemini when configured).

---

## Technology Stack

- **Frontend:** React 18, Vite 6, JavaScript, Tailwind CSS 3, React Router 6, Axios, Lucide React, Native WebSockets
- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, JWT (`python-jose`), `bcrypt`, Native FastAPI WebSockets
- **Database:** PostgreSQL (production) / SQLite WAL mode (local development fallback)
- **Realtime Scalability:** Optional Redis Pub/Sub (`redis.asyncio`)
- **AI:** Google Gemini via official `google-genai` SDK (with deterministic local fallbacks)
- **Deployment:** Render blueprint (`render.yaml`) + `backend/Dockerfile`

---

## Folder Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app, CORS, lifespan (DB, seed, Redis, simulator)
│   │   ├── database.py              # Engine, SQLite WAL pragmas, SessionLocal
│   │   ├── dependencies.py          # JWT & role dependencies
│   │   ├── core/                    # config.py, security.py, permissions.py
│   │   ├── models/                  # user, match, ball, prediction, chat, innings_summary
│   │   ├── schemas/                 # auth, match, prediction, chat, ai, admin
│   │   ├── routers/                 # health, auth, matches, predictions, leaderboard, chat, ask, admin
│   │   ├── services/                # teams, scoring, simulator, prediction_service,
│   │   │                            # match_facts, moderation_service, ai_service, pubsub
│   │   ├── websocket/               # manager.py (race-free replay), routes.py (/ws)
│   │   └── scripts/                 # init_admin.py, load_test_ws.py
│   ├── tests/                       # pytest suite (auth, scoring, ws, predictions, chat, ai)
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── public/                      # icon.svg, manifest.webmanifest, sw.js
│   ├── src/
│   │   ├── api/client.js            # Axios + WS URL builder (auto WSS on HTTPS)
│   │   ├── components/              # Navbar, Logo, Scoreboard, BallBadge, CommentaryFeed,
│   │   │                            # InningsHighlights, WicketBanner, OfflineBanner, etc.
│   │   ├── context/                 # AuthContext, MatchContext, ToastContext
│   │   ├── pages/                   # MatchCentre, Login, Signup, Predictions, Leaderboard,
│   │   │                            # Chat, AskMatch, Profile, AdminDashboard
│   │   ├── utils/format.js
│   │   ├── App.jsx, main.jsx, index.css
│   ├── index.html, package.json, vite.config.js, tailwind.config.js, postcss.config.js
│   └── .env.example
├── render.yaml
├── .env.example
├── .gitignore
├── ARCHITECTURE.md
└── README.md
```

---

## Local Setup & Startup

### 1. Backend

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # On Windows: Copy-Item .env.example .env

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The backend automatically:
- Creates database tables (`krikbuzz.db` SQLite fallback by default).
- Initializes the demo match with ID `demo`.
- Starts the background ball simulator (`SIMULATOR_ENABLED=true`, 1 ball every 3.0s).
- Serves Swagger UI at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env   # On Windows: Copy-Item .env.example .env

npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` and `/ws` directly to `http://localhost:8000` in development.

---

## Environment Variables

| Variable | Side | Default | Description |
|---|---|---|---|
| `DATABASE_URL` | Backend | `sqlite:///./krikbuzz.db` | PostgreSQL URL in production (`postgres://` auto-normalized) |
| `JWT_SECRET` | Backend | dev string | Secret key for signing JWT tokens (must be strong random in prod) |
| `JWT_ALGORITHM` | Backend | `HS256` | JWT signing algorithm |
| `JWT_EXPIRE_MINUTES` | Backend | `1440` | Token expiration window |
| `CORS_ORIGINS` | Backend | `http://localhost:5173,...` | Comma-separated allowed origins |
| `SIMULATOR_ENABLED` | Backend | `true` | Enable automatic background demo match simulator |
| `SIMULATOR_INTERVAL_SECONDS` | Backend | `3.0` | Seconds between simulated deliveries |
| `DEMO_MATCH_ID` | Backend | `demo` | Demo match identifier |
| `DEMO_OVERS_LIMIT` | Backend | `20` | Overs per innings before innings break / cycle reset |
| `ADMIN_EMAIL` | Backend | `""` | Optional email to auto-seed/promote admin on startup |
| `ADMIN_PASSWORD` | Backend | `""` | Password for seeded admin user |
| `ADMIN_NAME` | Backend | `Match Admin` | Display name for seeded admin user |
| `GEMINI_API_KEY` | Backend | `""` | Google Gemini API key (leave empty for local fallbacks) |
| `GEMINI_MODEL` | Backend | `gemini-2.5-flash` | Gemini model name |
| `REDIS_URL` | Backend | `""` | Optional Redis URL for multi-instance pub/sub |
| `VITE_API_BASE_URL` | Frontend | `http://localhost:8000` | Deployed backend HTTP base URL |
| `VITE_WS_BASE_URL` | Frontend | `ws://localhost:8000` | Deployed backend WS/WSS base URL |

---

## Admin Initialization

Public signup (`POST /api/auth/signup`) **always** assigns `role: "fan"`. Create an admin securely using either:

1. **Environment variables on startup:** set `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and optional `ADMIN_NAME`.
2. **CLI script:**
   ```bash
   cd backend
   python -m app.scripts.init_admin --email admin@example.com --password YourStrongPassword --name "Match Admin"
   ```

---

## Google Gemini API Setup

1. Obtain an API key from Google AI Studio.
2. Set `GEMINI_API_KEY=<your-key>` in `backend/.env` (or Render dashboard environment variables).
3. Restart the backend.
   - Commentary upgrades asynchronously to Gemini and broadcasts `commentary_update`.
   - Ask the Match formats grounded database facts naturally via Gemini.
   - Fan Chat adds Gemini moderation alongside fast local safety checks.
   - Innings highlights are polished into crisp broadcast bullets.
4. Without `GEMINI_API_KEY`, all features remain fully functional using deterministic local fallbacks.

---

## API Reference

| Method & Path | Auth | Description |
|---|---|---|
| `GET /api/health` | Public | Returns `{"status": "ok"}` |
| `POST /api/auth/signup` | Public | Registers a `fan` user; returns `{token, user}` |
| `POST /api/auth/login` | Public | Authenticates user; returns `{token, user}` |
| `GET /api/auth/me` | Bearer | Authenticated user profile & stats |
| `GET /api/matches` | Public | Lists available matches including `demo` |
| `GET /api/matches/:id` | Public | Match state, scoreboard, batters, bowler, last 6, summaries |
| `GET /api/matches/:id/balls?since=<seq>` | Public | Returns `{"balls": [...]}` for all `seq > since` |
| `POST /api/matches/:id/simulate` | Admin | Safe simulator action (`step`, `start`, `pause`, `resume`, `reset`) |
| `POST /api/matches/:id/predictions` | Bearer | Submit `{innings, over, bucket}` (`0-5`, `6-10`, `11+`) |
| `GET /api/matches/:id/predictions` | Bearer | User prediction history & open over status |
| `GET /api/matches/:id/leaderboard` | Public | Ranked leaderboard + tie-break rule |
| `GET /api/matches/:id/chat` | Public | Recent approved fan chat messages |
| `POST /api/matches/:id/chat` | Bearer | Send `{text}` (rate limit `429`, moderation `422`) |
| `POST /api/matches/:id/ask` | Public | Grounded Q&A `{question}` -> `{answer, grounded, provider, facts}` |
| `GET /api/admin/overview` | Admin | System metrics, WS clients, simulator status, users & moderation log |
| `WS /ws?matchId=<id>&since=<seq>` | Public | Ordered replay + live `ball`, `match_state`, `wicket`, `commentary_update`, `chat`, `leaderboard_update`, `innings_summary` |

---

## Running Tests & Load Test

### Automated Backend Tests
```bash
cd backend
pytest -v
```

### 50-Client Concurrent WebSocket Load Test
Start the backend with the simulator running, then run:
```bash
cd backend
python -m app.scripts.load_test_ws --url ws://127.0.0.1:8000/ws --match-id demo --clients 50 --duration 10
```

### Verified Test Results (Recorded Locally After Final Audit)
- **Backend pytest suite (`backend/tests/`):** **17/17 passed** in `12.94s` (auth signup/login/duplicates/RBAC/bcrypt hashing, cricket scoring/wides/no-balls/byes/leg-byes/wickets/strike rotation/bowler run charges/RRR, simulator start idempotency, prediction lifecycle/duplicates/late lock/exact+adjacent scoring/leaderboard, multi-cycle prediction isolation & permanent ball `seq` continuity, legacy SQLite schema migration, chat persistence/rate-limit `429`/moderation `422`, AI fallback commentary/grounded Ask the Match/ungrounded short-circuit guard/Gemini failure resilience, WebSocket replay, multi-client live broadcast, and replay/live transition race test).
- **Frontend production build (`vite build`):** **Passed** in `4.97s` (`1666 modules transformed`; `dist/index.html` 1.22 kB, CSS 32.75 kB, JS 327.39 kB).
- **Live 50-client concurrent WebSocket load test** (real `uvicorn` instance on `127.0.0.1:8012`, `SIMULATOR_INTERVAL_SECONDS=3.0`, replaying/listening from `seq=2`):
  - Pre-load state: `cycle=1, 3/0 (0.2 ov), seq=2` -> Post-load state: `cycle=1, 8/1 (0.5 ov), seq=6`
  - Connected clients: **50/50**
  - Unique live balls delivered to all 50 clients: **3/3**
  - Sequence/connection errors: **0**
  - Fan-out spread (min / avg / p95 / max): **14.4 / 24.4 / 31.0 / 31.0 ms**
  - Sub-1s fan-out SLA: **PASS**
- **Note:** Live external Google Gemini API calls and multi-instance Redis pub/sub sync were **not** exercised in this local environment because no `GEMINI_API_KEY` or `REDIS_URL` was supplied; fallback paths and simulated Gemini failure paths were verified.

---

## Deployment on Render

The repository includes `render.yaml` configured strictly with **free-tier Render resources**:
1. **`krikbuzz-db`** — Managed PostgreSQL database (`plan: free`).
2. **`krikbuzz-live-api`** — Python FastAPI web service (`plan: free`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`, simulator enabled at 3-second intervals).
3. **`krikbuzz-live-web`** — Static Vite site (`dist/` with SPA rewrite `/* -> /index.html`).

Post-deploy configuration in Render:
- Set `CORS_ORIGINS` on `krikbuzz-live-api` to your deployed frontend URL (e.g. `https://krikbuzz-live-web.onrender.com`).
- Set `VITE_API_BASE_URL` to `https://krikbuzz-live-api.onrender.com` and `VITE_WS_BASE_URL` to `wss://krikbuzz-live-api.onrender.com` on `krikbuzz-live-web`.
- Optionally set `GEMINI_API_KEY`, `REDIS_URL`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.

**Hosting caveats (Free Tier):**
- Render free web services **sleep after inactivity**, which **pauses the in-process demo ball simulator** while the backend sleeps. The backend wakes automatically on the next incoming request (causing a brief cold-start delay) and resumes simulating from the persisted database state.
- Keep a **single `uvicorn` worker** when `SIMULATOR_ENABLED=true` so only one simulator runs per instance. For multi-replica scaling, set `SIMULATOR_ENABLED=true` on only one instance and configure `REDIS_URL` on all replicas.
- Render's free PostgreSQL database (`plan: free` in `render.yaml`) **expires after 30 days**. Back up your data or upgrade `krikbuzz-db` to a persistent paid plan if long-term production data retention is needed.
- Rejected chat messages count toward the 5-per-10s rate limit window to discourage spam abuse.

---

## AI Usage Log

This application was developed autonomously using Google Antigravity to scaffold, implement, test, and verify the backend, frontend, automated test suite, load tester, and documentation. At runtime, optional Google Gemini integration (`google-genai`) is restricted strictly to ball commentary wording, grounded fact-based Q&A phrasing, chat moderation classification, and innings highlight rewriting—with deterministic local fallbacks whenever unavailable.

