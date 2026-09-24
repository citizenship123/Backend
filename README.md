# Ilm AI — Student and Research Hub

A shared home for students and researchers: find study groups, ask questions, find project collaborators, and work from shared sources. AI study tools support the group alongside private learning.

## Features

- **Community hub** — sign-in and registration lead to subject-based workspace discovery, with search and pagination.
- **Workspace discussions** — owners and admins create topics; members write inside them. Mention `#ilmai` to start an AI conversation visible to the whole group.
- **Lightweight by default** — static landing content, a 7.4 KB pre-sized logo (from an 895 KB source), batched discovery counts, bounded discussion pages, and no new dependencies. Community AI starts only when a member mentions `#ilmai` in a topic.

- **📚 Personal Knowledge Base** - Upload PDFs, DOCX, TXT, MD; automatic chunking + embeddings; organize materials into your own named collections
- **💬 AI Learning Companion** - Grounded RAG chat with exact citations, streaming responses, voice questions, and answers in English, Uzbek, or Russian
- **🧠 Quiz & Practice Mode** - Fresh questions from your materials (MCQ, short answer, true/false, fill-in-blank), three difficulty levels, per-answer explanations pointing back to the source
- **🔍 Knowledge Gap Detection** - Every completed quiz updates a per-topic Gaps Report with severity, evidence, and sections to revisit
- **📈 Learning Plan Generator** - Agentic day-by-day plans mapped to your documents, goal, and target date; adapts as you complete sessions
- **👤 Profile & Progress** - Sessions completed, knowledge score trend, topics covered, streaks, and learning goal with target date
- **📱 Telegram Bot** - Daily reminders at your chosen time, on-demand 5-question quizzes, streak celebrations
- **🆓 Free for everyone** - No paywall, no quotas: unlimited documents, quizzes, and learning plans
- **🔭 Observability** - Every LLM call logged (prompt, response, latency, tokens), Sentry error tracking, human evaluation harness

## Architecture

```mermaid
graph LR
    subgraph Client
        FE[Next.js 14 frontend]
        TG[Telegram]
    end
    subgraph Server
        NG[Nginx] --> API[FastAPI]
        API --> PG[(PostgreSQL)]
            API --> FS[(File storage)]
    end
    subgraph AI
        LLM[Gemini / OpenAI<br/>chat completions]
        EMB[Embeddings]
    end
    FE --> NG
    TG -->|webhook| NG
    API -->|RAG · quiz · planner agents| LLM
    API -->|document ingestion| EMB
```

**Document ingestion:** upload → extract text → chunk → embed → store (chunks + embeddings in PostgreSQL).
**Chat:** query → retrieve top chunks → grounded generation with citations → conversation memory persisted per session.
**Agents:** learning-plan agent (tools: knowledge gaps, topics, days-until-goal), quiz generator + answer explainer, gap-detection after each quiz session.

## Tech Stack

### Backend
- **FastAPI** (Python 3.11)
- **PostgreSQL** with **pgvector** for vector storage
- **SQLAlchemy** ORM with Alembic migrations
- **Gemini or OpenAI** (OpenAI-compatible API) for chat + embeddings

### Frontend
- **Next.js 14** with App Router
- **TypeScript**
- **Tailwind CSS** with shadcn/ui components
- **React Query** for data fetching

### Infrastructure
- **Docker** & **Docker Compose**
- **GitHub Actions** CI/CD
- **Sentry** for error monitoring

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- PostgreSQL 15+ (with pgvector extension)

### Using Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/ssamadjon3106/ilm-ai.git
cd ilm-ai

# Copy environment files
cp .env.example .env
cp frontend/.env.example frontend/.env
# Set SECRET_KEY and JWT_SECRET_KEY (32+ characters) and POSTGRES_PASSWORD
# (a unique URL-safe value) in .env before starting services.

# Start all services
docker compose up -d

# The frontend will be available at http://localhost
# The API will be available at http://localhost/api/v1
```

### Manual Setup

#### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Run database migrations
alembic upgrade head

# Start the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Start development server
npm run dev
```

## Project Structure

```
ilm-ai/
├── backend/
│   ├── app/
│   │   ├── models/         # Database models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── routes/         # API endpoints
│   │   ├── services/       # Business logic
│   │   ├── config.py       # Configuration
│   │   └── database.py     # Database connection
│   ├── alembic/            # Database migrations
│   ├── tests/              # Test suite
│   ├── main.py             # FastAPI entry point
│   └── requirements.txt    # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── app/            # Next.js App Router
│   │   ├── components/     # React components
│   │   ├── lib/            # Utilities & API client
│   │   └── hooks/          # Custom hooks
│   ├── package.json
│   └── next.config.js
├── docs/                   # Documentation
├── docker-compose.yml      # Docker services
├── Dockerfile              # Backend container
└── .github/workflows/      # CI/CD pipeline
```

## API Documentation

Once the backend is running, visit:
- Swagger UI: `http://localhost/docs` (Docker) or `http://localhost:8000/docs` (manual)
- ReDoc: `http://localhost/redoc` (Docker) or `http://localhost:8000/redoc` (manual)

### Endpoint overview (`/api/v1`)

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/google`, `POST /auth/refresh`, `GET/PUT /auth/me` |
| Community | `GET /workspaces/discover`, `GET/POST /workspaces`, `POST /workspaces/join`, `POST /workspaces/{id}/join`, `GET/POST /workspaces/{id}/posts`, `PATCH/DELETE /workspaces/{id}/posts/{post_id}` |
| Documents | `POST /documents/upload`, `GET /documents`, `GET /documents/topics`, `PATCH /documents/{id}`, `DELETE /documents/{id}`, `GET /documents/{id}/chunks` |
| Chat | `POST /chat`, `POST /chat/stream` (SSE), `POST /chat/transcribe`, `GET/DELETE /chat/conversations…` |
| Quizzes | `POST /quizzes/generate`, `POST /quizzes/{id}/attempts`, `POST /quizzes/attempts/{id}/answers`, `GET /quizzes/history` |
| Learning | `POST /learning/plans/generate`, `GET /learning/plans/{id}/days`, `POST /learning/plans/{id}/days/{n}/complete`, `GET /learning/knowledge-gaps`, `GET/POST/PUT /learning/goals` |
| Profile | `GET /profile/stats` |
| Telegram | `POST /telegram/webhook`, `POST /telegram/link/generate-code`, `GET/DELETE /telegram/link/me` |

## Community behavior and rollout

Run `alembic upgrade head` from `backend` before serving the new discussion API. Migration
`e5a6b7c8d9f0` adds `workspace_posts`; existing documents and memberships are preserved.

Public visibility makes a group discoverable; its discussion and documents still require
membership. Private groups remain invitation-only. Posts contain at most 4,000 characters.
Only owners and admins create topics; members reply inside topics and shared AI threads.
Older root posts remain readable history and cannot receive new replies. Authors retain posts
after leaving but lose group access; remaining admins can moderate them. Deleting a topic
deletes its messages and AI threads; deleting a workspace
also deletes its discussions, while preserving uploaded documents.

Discussion reads default to 20 records (maximum 50) and accept `parent_id` for replies and
`before` for an older-ID cursor. With the composite feed index, database retrieval is
O(log N + k) for k returned posts under normal B-tree lookup assumptions; response assembly
uses O(k) time and memory. Discovery uses four queries per populated page, with O(k) response
assembly and memory; count aggregation still depends on matching memberships/documents.
Refreshing retrieves new replies; there is no background polling, email, or push delivery.

Community labels support English, Uzbek, and Russian. Existing study-tool screens have
partial localization. No public deployment or global adoption is implied by local tests.

## Evaluation

The human evaluation harness (rubric + collection + rating + report tooling for the
required 50 rated companion responses) lives in [`backend/evaluation/`](backend/evaluation/) —
see [docs/EVALUATION.md](docs/EVALUATION.md). LLM calls are logged to `backend/logs/llm_calls.jsonl`
with prompt, response, latency, and token counts.

## Environment Variables

### Backend (.env)

```env
# Application
APP_NAME="Ilm AI"
APP_ENV=development
SECRET_KEY=your-secret-key

# Database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ilm_ai

# AI provider (gemini or openai)
AI_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-key

# JWT
JWT_SECRET_KEY=your-jwt-secret

# Optional integrations
TELEGRAM_BOT_TOKEN=...
GOOGLE_CLIENT_ID=...          # Google OAuth sign-in
RESEND_API_KEY=...            # HTTPS email delivery for password reset
EMAIL_FROM="Ilm AI <login@your-verified-domain.com>"
FRONTEND_URL=https://ilm-ai-green.vercel.app
SENTRY_DSN=...
```

See [.env.example](.env.example) for the full list.

### Frontend (.env)

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_GOOGLE_CLIENT_ID=...   # same client ID as the backend, enables the Google button
```

The existing Ilm AI Google OAuth Web client already authorizes
`https://ilm-ai-green.vercel.app`. Its public client ID is the default in both
apps; set `GOOGLE_CLIENT_ID` on Render and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` on
Vercel only to use a different client. For password recovery, verify a sending
domain in Resend and set `RESEND_API_KEY`
and `EMAIL_FROM` on Render. Password reset links expire after 30 minutes and
can be used once. The API returns 503 if email delivery is not configured.

## Development

### Running Tests

```bash
# Backend tests
cd backend
pytest

# Frontend static verification (component tests are the next coverage layer)
cd frontend
npm run typecheck
npm run lint
npm run build
```

### Code Quality

```bash
# Backend linting
black . --check
isort --check-only .
flake8 .

# Frontend linting
npm run lint
```

### Pre-commit Hooks

```bash
# Install pre-commit hooks
pre-commit install
```

## Deployment

### Production with Docker Compose (recommended)

```bash
# On the server (any VPS with Docker):
cp .env.example .env      # fill in real secrets — never commit .env
./deploy.sh               # validates env, builds, starts, migrates, health-checks
```

`deploy.sh` runs `docker compose -f docker-compose.yml -f docker-compose.prod.yml`
which brings up PostgreSQL (pgvector), the API (with Alembic migrations),
the Next.js frontend, and Nginx (rate limiting, security headers, SSE streaming
support) on port 80. Point your domain at the server and terminate TLS with
your provider of choice (e.g. Cloudflare, Caddy, or certbot in front of Nginx).

After deploying, set the external webhook:
- **Telegram**: `TELEGRAM_WEBHOOK_URL=https://<domain>/api/v1/telegram/webhook` (set automatically on startup in production)

### Branches and releases

- `development` is the default integration branch. Start feature branches from it
  and open pull requests back to it. Push and verify changes here first.
- `production` contains released code. Render and Vercel track this branch for
  live deployments. Render waits for CI checks to pass. Release with a pull request from `development` to `production`
  after CI and preview checks pass; do not develop directly on it.
- `main` is retained for history and is no longer the release branch.

Before merging a release, check backend tests (including PostgreSQL migration
regression), lint, frontend types/build, security scans, and the preview. After
merging, verify both hosting deployments and API health. Keep database migrations
backward compatible; roll back application code without blindly downgrading data.
Bring emergency fixes back into `development` immediately.

Branches alone do not isolate data. Development must use local/test databases
and credentials. A Vercel preview configured against the live API still accesses
production data; use a separate staging API/database before testing real writes.
Render free-plan upload storage remains ephemeral across deployments.

GitHub branch protection is not currently available on this private repository's
plan. Until it is enabled, PRs and successful checks are a required team convention,
not a server-enforced merge restriction. Do not bypass them with direct release pushes.

### CI/CD

The project uses GitHub Actions for:
- Linting (Black, isort, flake8)
- Testing with an enforced coverage floor
- Blocking security and dependency scans (Bandit and pip-audit)
- Docker image building and pushing

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

### Ask Ilm AI in a community

Write `#ilmai` inside a topic, for example: `#ilmai explain processes and threads`.
This opens a shared AI thread in the left sidebar. All workspace members can read and continue
it without repeating the mention. Mentions are case-insensitive; `#ilmaix` does not trigger it.
The existing configured AI provider receives the topic title, AI thread starter, up to four
preceding messages in that AI thread, and the current message. This does not
search uploaded documents, other communities, or private chats. Review AI answers for accuracy.

Generation uses a 60-second HTTP timeout, a 1,500-token output budget, and no automatic
retries. A member with five posts in the previous minute must wait before another AI
request; ordinary topic messages remain available. The original message is committed
before generation. Provider failure produces a visible failure reply, so users can retry
inside the AI thread. No background queue is used;
an interrupted server request can leave the original message without an AI reply.
Visible community views refresh every 10 seconds; manual Refresh remains available.

### Community chat layout

Community pages use a full-height chat layout with a community switcher, topic navigation, a shared AI thread list, and a member sidebar. General shows topics and older read-only roots. Desktop Enter sends and Shift+Enter inserts a newline; mobile uses the send button. Visible views refresh every 10 seconds. Shared documents, invitations, member management, and leave/delete actions are under Resources.
