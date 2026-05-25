# PathForge

Generate, refine, and track personalized learning roadmaps, visualized as
interactive node graphs. Roadmaps are produced server-side by PathForge and
persisted per user.

- **Backend**: Flask + SQLAlchemy + JWT (PyJWT) + bcrypt
- **Database**: PostgreSQL 16
- **Frontend**: Plain HTML / CSS / vanilla JS + D3.js (no build step)
- **LLM provider**: `groq` Python SDK, model `llama-3.3-70b-versatile`
- **Containerization**: Docker + Docker Compose
- **Infrastructure as Code**: Terraform with the `kreuzwerker/docker` provider
- **CI/CD**: GitHub Actions (flake8 + pytest on every push, Docker Hub
  publish on merge to `main`)

## Features

- JWT auth with bcrypt-hashed passwords; token stored in `localStorage`.
- Roadmap generation: submit a topic, the backend returns a 3-level
  (Beginner / Intermediate / Master) ordered roadmap, persisted to
  PostgreSQL.
- A `(user_id, topic_name)` unique constraint prevents duplicate roadmaps
  per user, enforced at the database level.
- Roadmap refinement chatbot: add a single topic to a level, or remove an
  existing topic. Cannot regenerate the whole roadmap.
- Visual D3 node graph with directional arrows showing learning order.
  Switch between levels with tabs. Click any node to toggle completion.
- Dashboard showing all roadmaps as cards with per-roadmap progress %.
- "All Topics" page with a flat, filterable view across every roadmap.

## Project layout

```
pathforge/
├── app/
│   ├── __init__.py        Flask app factory
│   ├── config.py
│   ├── extensions.py
│   ├── auth/              JWT + register/login routes
│   ├── roadmaps/          Roadmap CRUD + LLM client + chatbot
│   ├── models/            SQLAlchemy models
│   ├── templates/         Jinja templates (server-rendered HTML shells)
│   └── static/            CSS + JS
├── terraform/             Docker provider IaC
├── tests/                 pytest suite
├── .github/workflows/     CI + CD
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Quickstart with Docker Compose

1. Copy the env template and fill in your Groq key:

   ```bash
   cp .env.example .env
   # edit .env and set GROQ_API_KEY=...
   ```

2. Build and run:

   ```bash
   docker compose up --build
   ```

3. Open http://localhost:4567.

The PostgreSQL data is persisted in the `pathforge_pgdata` Docker volume.

## Quickstart with Terraform (Docker provider)

This provisions the same stack (Flask + Postgres + Docker network + named
volume) using Terraform instead of Compose.

1. Make sure Docker Desktop is running.
2. Copy the example tfvars and fill in real values:

   ```bash
   cd terraform
   cp terraform.tfvars.example terraform.tfvars
   # edit terraform.tfvars and at minimum set groq_api_key
   ```

3. Provision:

   ```bash
   terraform init
   terraform apply
   ```

4. Visit the URL printed as the `web_url` output (default http://localhost:4567).

To pull a published Docker Hub image instead of building locally:

```hcl
build_local_image = false
web_image         = "yourdockerhub/pathforge:latest"
```

To tear it all down:

```bash
terraform destroy
```

## Local Python development (no Docker)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy .env.example .env          # then edit it
$env:FLASK_APP="wsgi.py"; $env:AUTO_CREATE_TABLES="1"
flask run
```

You will need a Postgres reachable at `DATABASE_URL`, or you can point
`DATABASE_URL` at SQLite for quick experiments
(`sqlite:///pathforge.db`); the schema is portable.

## Running tests and lint

```bash
flake8 app tests
pytest
```

The pytest suite uses an in-memory SQLite database and patches the LLM
client, so no real network calls are made.

## API summary

All `/api/roadmaps/*` endpoints require an `Authorization: Bearer <token>` header.

| Method | Path                                          | Purpose                                      |
| -----: | :-------------------------------------------- | :------------------------------------------- |
|  POST  | `/api/auth/register`                          | Create an account, returns `{user, token}`.  |
|  POST  | `/api/auth/login`                             | Log in, returns `{user, token}`.             |
|   GET  | `/api/auth/me`                                | Current user (verifies token).               |
|   GET  | `/api/roadmaps`                               | List the user's roadmaps with progress.     |
|  POST  | `/api/roadmaps`                               | Generate a new roadmap from `{topic}`.       |
|   GET  | `/api/roadmaps/<id>`                          | Full roadmap with topics grouped by level.   |
| DELETE | `/api/roadmaps/<id>`                          | Delete a roadmap (cascade deletes topics).   |
|   GET  | `/api/roadmaps/topics/all`                    | Flat view across every roadmap.              |
|  POST  | `/api/roadmaps/topics/<id>/complete`          | Toggle topic completion.                     |
|  POST  | `/api/roadmaps/<id>/chat`                     | Refinement: add or remove a single topic.    |

## Database schema

| Table              | Columns                                                                                          |
| ------------------ | ------------------------------------------------------------------------------------------------ |
| `users`            | `id`, `username` (uniq), `email` (uniq), `password_hash`, `created_at`                           |
| `roadmaps`         | `id`, `user_id` (FK), `topic_name`, `created_at`, **uniq(`user_id`, `topic_name`)**              |
| `roadmap_topics`   | `id`, `roadmap_id` (FK), `level`, `title`, `description`, `order_index`                          |
| `topic_completions`| `id`, `user_id` (FK), `roadmap_topic_id` (FK), `completed_at`, uniq(`user_id`, `roadmap_topic_id`) |

## CI / CD

- **CI** (`.github/workflows/ci.yml`): triggered on every push and pull
  request. Sets up Python 3.12, runs `flake8 app tests`, then `pytest`.
- **CD** (`.github/workflows/cd.yml`): triggered on pushes to `main`. Logs
  in to Docker Hub and pushes
  `${DOCKERHUB_USERNAME}/pathforge:latest` plus `${DOCKERHUB_USERNAME}/pathforge:sha-<full-commit-sha>`.

Required GitHub Actions secrets for CD:

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

## Security notes

- Passwords are hashed with bcrypt (cost 12).
- JWTs are HS256-signed with `JWT_SECRET_KEY`. Default lifetime is 24 hours
  (`JWT_EXPIRATION_HOURS`).
- Always change `SECRET_KEY` and `JWT_SECRET_KEY` from their defaults in
  any non-development deployment.
- The `(user_id, topic_name)` unique constraint is enforced both
  case-insensitively at the application level and (case-sensitively) at the
  database level as defense in depth.
