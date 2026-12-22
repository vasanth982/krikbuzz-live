# Krikbuzz Live — System Architecture

This document explains the engineering architecture, real-time delivery guarantees, database design, AI grounding strategy, scaling path, and known trade-offs behind **Krikbuzz Live**.

## 1. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Clients["Clients (Browser / PWA / Mobile)"]
        UI["React + Vite + Tailwind UI"]
        SW["Service Worker (App Shell + Stale Cache)"]
    end

    subgraph Backend["FastAPI Application Instance"]
        API["REST Routers\n(/api/health, /auth, /matches,\n/predictions, /chat, /ask, /admin)"]
        WS["WebSocket Endpoint\n(/ws?matchId=demo&since=seq)"]
        MGR["ConnectionManager\n(Per-Match Lock + Per-Client Queues)"]
        SIM["MatchSimulator\n(Single Asyncio Background Loop)"]
        SCORE["Cricket Scoring Engine\n(Integer legal_balls, Extras, Wickets)"]
        PRED["Prediction Engine\n(Lock Checks + Tx Scoring)"]
        MOD["Moderation Service\n(Local Rules + Optional Gemini)"]
        AI["AI Service\n(Gemini SDK + Grounded Fallback)"]
        FACTS["Match Facts Service\n(DB-Derived Ground Truth)"]
        PUB["RedisPubSubBridge\n(Optional Multi-Instance Bus)"]
    end

    subgraph Data["Persistence & External Services"]
        DB[("PostgreSQL (prod) /\nSQLite WAL (local)")]
        REDIS[("Redis Pub/Sub\n(Optional)")]
        GEMINI["Google Gemini API\n(Optional)"]
    end

    UI <-->|"HTTPS / Axios (JWT)"| API
    UI <-->|"WSS / Native WS"| WS
    SW -.-> UI

    API --> DB
    API --> PRED
    API --> MOD
    API --> FACTS
    FACTS --> DB
    FACTS --> AI
    MOD -.-> GEMINI
    AI -.-> GEMINI

    SIM --> SCORE
    SCORE --> DB
    SIM -->|"Commit BEFORE Broadcast"| MGR
    SIM -.->|"Async Non-Blocking"| AI
    AI -.->|"commentary_update"| MGR

    WS <--> MGR
    MGR <--> PUB
    PUB <-.-> REDIS
```

## 2. Database Entity Relationships

```mermaid
erDiagram
    USERS {
        int id PK
        string name
        string email UK
        string hashed_password
        string role
        datetime created_at
    }
    MATCHES {
        string id PK
        string match_name
        string team_a
        string team_b
        string status
        int current_innings
        string batting_team
        string bowling_team
        int total_runs
        int wickets
        int legal_balls
        int overs_limit
        int target
        int match_cycle
        datetime updated_at
    }
    BALLS {
        int id PK
        string match_id FK
        int match_cycle
        int seq UK
        int innings
        int over_number
        int ball_number
        string batter
        string bowler
        int batter_runs
        int extras
        int total_runs
        string extra_type
        bool is_legal
        bool wicket
        string wicket_type
        text commentary
        string commentary_source
        datetime created_at
    }
    PREDICTIONS {
        int id PK
        int user_id FK
        string match_id FK
        int match_cycle
        int innings
        int over_number
        string bucket
        int actual_runs
        int points
        string status
        datetime created_at
    }
    CHAT_MESSAGES {
        int id PK
        int user_id FK
        string match_id FK
        text text
        string moderation_status
        string moderation_reason
        datetime created_at
    }
    INNINGS_SUMMARIES {
        int id PK
        string match_id FK
        int match_cycle
        int innings
        text highlights_json
        string provider
        datetime created_at
    }

    USERS ||--o{ PREDICTIONS : submits
    USERS ||--o{ CHAT_MESSAGES : sends
    MATCHES ||--o{ BALLS : records
    MATCHES ||--o{ PREDICTIONS : scores
    MATCHES ||--o{ CHAT_MESSAGES : hosts
    MATCHES ||--o{ INNINGS_SUMMARIES : summarizes
```

Key constraints:
- `balls`: `UNIQUE(match_id, seq)` guarantees strictly increasing, non-duplicate sequence numbers per match forever (even across looping match cycles).
- `predictions`: `UNIQUE(user_id, match_id, match_cycle, innings, over_number)` (`uq_prediction_user_match_cycle_innings_over`) enforces at most one prediction per user per innings, over, and match cycle at the database level.
- **Match Cycle Migration**: `database.py::_migrate_predictions_match_cycle()` runs idempotently during `init_db()` so pre-existing SQLite databases (via safe table rebuild) and PostgreSQL databases (via `ALTER TABLE`) automatically gain `match_cycle` (defaulting legacy rows to `1`) and the cycle-scoped unique constraint without losing data.
- SQLite enables `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, and a 30s `busy_timeout` for smooth concurrent reads and simulator writes in local development.

## 2.1 Match Cycle Design

The `demo` match loops forever while preserving full historical auditability:
- `matches.match_cycle` starts at `1` and increments whenever a completed match resets or an admin triggers `reset`.
- `balls.match_cycle` records which cycle a ball belongs to, while `balls.seq` **never resets** and remains strictly increasing per `match_id` forever (`1, 2, 3, ...`) so WebSocket `since=<seq>` replay works seamlessly across cycle boundaries.
- `predictions.match_cycle` ties every prediction to the cycle in which it was submitted:
  - Users can predict the same `(innings, over)` again in a new match cycle.
  - Duplicate submissions within the same cycle are rejected with `HTTP 409`.
  - `score_completed_over()` filters strictly on both `Prediction.match_cycle == match.match_cycle` and `Ball.match_cycle == match.match_cycle`, preventing stale pending predictions from an earlier cycle from ever being scored against a later cycle's runs.
  - Cumulative points, exact/adjacent hits, and leaderboard rankings persist across cycles.
- `innings_summaries.match_cycle` scopes 1st/2nd innings highlights per cycle.

## 3. Automatic Ball Simulator Lifecycle

- Managed exclusively inside FastAPI's `lifespan` context manager (`app/main.py`).
- Guarded by `simulator.is_running` and an `asyncio.Lock` (`_step_lock`) so neither reloads nor admin `/simulate` calls can spawn duplicate simulator tasks or race on `seq`.
- **Every delivery follows strict commit-before-broadcast ordering**:
  1. Compute crease state (striker, non-striker, bowler) deterministically from stored balls of the current `match_cycle`.
  2. Pick a weighted realistic T20 outcome (dot, 1, 2, 3, 4, 6, wide, no-ball, bye, leg-bye, wicket).
  3. Build immediate deterministic fallback commentary.
  4. Apply cricket rules in `apply_delivery_to_match()` (integer `legal_balls`, extras tracked separately from batter runs, wides/no-balls do not increment `legal_balls`).
  5. When a legal ball completes an over (`legal_balls % 6 == 0`), score all pending predictions for that over inside the **same DB transaction**.
  6. Handle innings transitions (`innings_break` with target calculation + 3 factual highlights) and match completion (`completed` with result text -> resets to a new `match_cycle` after a short pause while preserving every historical ball and increasing `seq`).
  7. `db.commit()`.
  8. Broadcast `ball`, `match_state`, and optional `wicket` / `leaderboard_update` events over WebSockets immediately.
  9. If `GEMINI_API_KEY` is configured, spawn a **non-blocking background task** to upgrade commentary with Gemini and emit a `commentary_update` event afterward. The scoreboard is never delayed by AI latency.

## 4. WebSocket Architecture & Race-Free Replay

```mermaid
sequenceDiagram
    participant C as Reconnecting Client (since=42)
    participant M as ConnectionManager
    participant DB as Database
    participant S as MatchSimulator

    C->>M: WS Connect /ws?matchId=demo&since=42
    M->>M: Acquire per-match lock (μs)
    M->>M: Register session (replaying=true)
    M->>M: Release lock
    par DB Replay Query
        M->>DB: SELECT * FROM balls WHERE match_id='demo' AND seq > 42 ORDER BY seq
    and Live Ball Generated Concurrently
        S->>DB: INSERT ball seq=45 & COMMIT
        S->>M: broadcast(ball seq=45)
        M->>C: Append seq=45 to session.buffer (since replaying=true)
    end
    DB-->>M: Return balls seq=43, 44, 45
    M-->>C: Send seq=43, 44, 45 directly
    M->>M: Acquire per-match lock (μs)
    M->>M: Drain session.buffer: skip seq<=45 (dedupe!)
    M->>M: Set replaying=false, start per-client writer task
    M->>M: Release lock
    Note over C,M: Live events now flow via non-blocking asyncio.Queue
```

This 3-phase design guarantees:
- **Zero missed balls** during reconnect.
- **Zero duplicates** even when a live ball commits mid-replay.
- **Strict ascending `seq` order**.
- **Slow client isolation**: each active client owns a bounded `asyncio.Queue` drained by its own writer task so one stalled socket cannot block fan-out to other fans.

## 5. Prediction Scoring & Tie-Breaking

- **Buckets**: `0-5`, `6-10`, `11+`.
- **Locking**: Any delivery recorded in `over_number` (including an opening wide or no-ball) or `legal_balls > (over_number - 1) * 6` locks that over against new predictions (`HTTP 409`).
- **Scoring** (transactional inside over completion):
  - Exact bucket match: **10 points**
  - Adjacent bucket match (`|index_diff| == 1`): **3 points**
  - Otherwise: **0 points**
- **Leaderboard tie-break rule**:
  `total_points DESC, exact_predictions DESC, accuracy DESC, username ASC, user_id ASC`.

## 6. AI Grounding & Chat Moderation Strategy

- **Fact Extraction First**: `app/services/match_facts.py` calculates all cricket statistics directly from the database (current score, wickets, overs, CRR, RRR, target, top scorer, batter runs, bowler figures, previous over summary, last wicket, extras).
- **Ask the Match**:
  - `answer_from_facts_deterministic()` checks data availability and out-of-scope / prompt-injection patterns **first**. When `grounded == False`, `answer_match_question()` returns an honest refusal immediately without even calling Gemini.
  - When `grounded == True` and `GEMINI_API_KEY` is configured, only the structured JSON facts subset is passed to Gemini with strict anti-hallucination rules.
  - If Gemini fails or times out, it degrades cleanly to the deterministic database-derived answer without crashing.
- **AI Commentary**:
  - Uses only the single delivery's real fields and current score.
  - Falls back to deterministic cricket commentary without delaying live delivery.
- **Chat Moderation**:
  - Rate limit: 5 messages per user per 10 seconds (`HTTP 429`).
  - Layer 1: Deterministic local pattern check catches profanity, slurs, harassment, threats, repeated-char spam, and multi-link spam instantly (`HTTP 422`).
  - Layer 2 (optional): Gemini classification when configured. If Gemini errors/times out, chat stays available using Layer 1.

## 7. Multi-Instance Scaling with Redis Pub/Sub

- When `REDIS_URL` is configured, `RedisPubSubBridge` subscribes to `krikbuzz:match:*` across all backend instances.
- Each event envelope carries `origin: <instance_id_uuid>` so instances skip echoing their own published events.
- When deploying multiple backend replicas:
  1. Use PostgreSQL as the single source of truth.
  2. Set `SIMULATOR_ENABLED=true` on **exactly one** designated simulator/worker instance (and `SIMULATOR_ENABLED=false` on additional API replicas) to avoid duplicate deliveries.
  3. Point all instances at the same `REDIS_URL` so every replica fans out balls, chat, and leaderboard updates to all connected WebSocket clients.

## 8. Known Limitations & Engineering Trade-Offs

- **Hosting Free Tiers & Database Retention**: `render.yaml` configures all Render resources on free tiers (`plan: free` for both `krikbuzz-live-api` and `krikbuzz-db`, and a static site for `krikbuzz-live-web`). Render free web services sleep after inactivity, which pauses the in-process simulator loop while the backend is asleep; the simulator resumes from the persisted DB state when a new request wakes the service. Render's free PostgreSQL database **expires after 30 days**, so back up data or upgrade to a paid plan for long-term retention.
- **Single Worker Requirement for In-Process Simulator**: Keep a single `uvicorn` worker when `SIMULATOR_ENABLED=true`. For multi-worker or multi-replica deployments, enable `SIMULATOR_ENABLED=true` on exactly one worker/service and configure `REDIS_URL` on all instances.
- **Database Rate Limiting**: Chat rate limiting queries `chat_messages` by `user_id` and `created_at` (works across multiple instances without Redis). Under very high write traffic, moving the sliding-window counter to Redis would reduce DB load.
- **Rejected Messages Count Toward Chat Window**: Rejected/moderated chat attempts are persisted with `moderation_status="rejected"` and count toward the 5-messages-per-10-seconds rate limit window to deter abuse spamming.
- **Unfinished Legacy Pending Predictions**: If a match cycle resets before an over is completed, any pending prediction from that earlier cycle stays `status="pending"` rather than being erroneously scored against a future cycle.
- **External Integrations Not Live-Tested Locally**: Gemini API calls and multi-instance Redis pub/sub require live credentials (`GEMINI_API_KEY`, `REDIS_URL`); local fallbacks and simulated failure paths are covered by automated tests.

