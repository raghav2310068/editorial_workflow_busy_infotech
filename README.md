# Editorial Workflow

A Django REST Framework API with a React interface for a small newsroom. Writers draft stories in assigned sections; editors review, approve, schedule, publish, and track changes through an article timeline.

## Features

- Email/password accounts with writer and editor permissions. Public signup creates writer accounts only.
- Editor promotions are requested by an editor and require a second, distinct editor's approval before the writer role changes.
- In-app inbox notifications alert writers when assigned to an article and users/editors when a promotion is approved.
- Section ownership, writer assignments, archive and restore.
- Clear two-level writer assignments: section membership grants section visibility and draft creation; editors can assign up to two additional eligible writers to each article, and assigned co-writers can edit and submit it. The primary author is separate from those two slots.
- Article lifecycle: Draft → In Review → Approved → Scheduled → Published. Editors cannot approve their own articles.
- Post-publication revisions that replace live copy only when published, plus append-only timeline events and comments.
- Server-side article search, section/status/author filters, sorting, and pagination.
- Editor bulk schedule/unpublish with a result for each selected article; calendar CSV export.
- Dashboard counts and breakdowns, an eight-week published chart, and overdue schedule alerts with dismissal per scheduled time.

## Requirements

- Python 3.12 or later (Django 6)
- pip

## Local setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open <http://127.0.0.1:8000/> for the server-rendered interface or <http://127.0.0.1:8000/app/> for the React interface. The default local database is SQLite (`db.sqlite3`). The seed command creates demo users, sections, assignments, and sample articles. It is idempotent for users, sections, and assignments; sample articles are seeded only when the database has no articles.

To develop the React interface separately:

```powershell
cd frontend
npm install
npm run dev
```

Vite runs at <http://127.0.0.1:5173/> and proxies `/api` requests to Django at port 8000.

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Editor | `maya.editor@newsroom.test` | `editor1234` |
| Editor | `omar.editor@newsroom.test` | `editor1234` |
| Writer | `elena.writer@newsroom.test` | `writer1234` |
| Writer | `devon.writer@newsroom.test` | `writer1234` |

These credentials are for local/demo use only. A pre-existing account with the same email is not reset by the seed command.

## Configuration

Settings load `.env` from the project root. `.env.example` documents the supported values:

- `DJANGO_SECRET_KEY`: secret key (the fallback in settings is development-only).
- `DJANGO_DEBUG`: `True` locally; set `False` for production.
- `DJANGO_ALLOWED_HOSTS`: comma-separated host names.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated trusted origins when needed.
- `DATABASE_URL`: optional PostgreSQL URL. Leave empty to use SQLite. Only `postgres://` and `postgresql://` schemes are accepted.

## Editor promotions and notifications

An editor can open **Team** and request promotion for a writer. The request counts as the first editor approval; a different editor must approve it on the same page. Only then does the account become an editor. The promoted user and both participating editors receive an in-app notification in **Inbox**. Article assignees receive an inbox notification when an editor assigns them. Public signup remains writer-only. To establish the first editor in a new deployment, a superuser must create or update the account in Django Admin; this workflow is for promoting writers after the newsroom has editors.

## Tests and checks

```powershell
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

The test suite exercises role enforcement, sections and assignments, lifecycle rules, revisions and history, article discovery, bulk actions, CSV export, and overdue alerts.

## Deploy React on Cloudflare Pages and Django on Render

The React frontend is deployed as a Cloudflare Pages site. Its Pages Function proxies `/api/*` to Django, keeping session and CSRF cookies on the Pages hostname. Django and PostgreSQL run as a separate Render service/database; Cloudflare Pages cannot run this Django application directly.

1. Deploy the Django API and database from the repository's `render.yaml` using Render Blueprints. Select the `drf-react-conversion` branch when connecting the repository. Keep the generated `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, and PostgreSQL `DATABASE_URL`. Copy the deployed API origin, for example `https://editorial-workflow.onrender.com`.
2. Create a Cloudflare Pages project connected to the same repository branch. Set the project root to `frontend`, build command to `npm run build`, and output directory to `dist`.
3. In Cloudflare Pages **Settings → Variables and Secrets**, add `DJANGO_API_ORIGIN` as a production variable with the Render API origin from step 1 (origin only: no path or trailing API route). Redeploy Pages after setting it.
4. In Render's web-service environment, set `DJANGO_CSRF_TRUSTED_ORIGINS` to the exact Cloudflare Pages origin created in step 2, such as `https://editorial-workflow.pages.dev`. For a custom domain, use its `https://` origin instead. After changing it, redeploy the API.
5. Open the Pages URL and verify sign-in, article/section workflows, Inbox, and CSV export. To create the initial editor, create a superuser from Render's shell, then use Django Admin to create an editor account. Do not use the public demo credentials for production. Use Render's `/healthz` endpoint to confirm API/database health.

For local development, set `DJANGO_CSRF_TRUSTED_ORIGINS` if needed and run Django on port 8000, then run Vite in `frontend/`; Vite proxies `/api` directly to Django. Do not configure Django's `CSRF_TRUSTED_ORIGINS` as a wildcard for all Cloudflare Pages sites. Preview deployments need their exact origin added before session-authenticated POST requests will pass CSRF validation.

The Render Blueprint currently selects the free Postgres tier. Render states free Postgres databases expire 30 days after creation, and free web services may spin down while idle. Use persistent paid hosting for data you need to keep; see [Render's free service limits](https://render.com/docs/free).

## Deploy the server-rendered Django app with Render only

The repository includes a Render Blueprint in `render.yaml`. This deploys the Django API and server-rendered interface. To deploy the React interface, use the Cloudflare Pages + Render setup above. Push the project to a Git repository, create a Blueprint in the Render dashboard, connect this repository, and apply the Blueprint. It provisions a Python web service and PostgreSQL database, generates `DJANGO_SECRET_KEY`, runs migrations and static collection during build, and checks `/healthz`.

The `seed_demo` command creates the reviewer demo accounts and sample articles. The Render Blueprint does not run it automatically; run it once against the deployment database using an available one-off command mechanism before relying on the demo credentials. The demo passwords above are intentionally public and must not be reused for real accounts.

The Blueprint currently selects Render's free Postgres tier. Render states that free Postgres databases expire 30 days after creation; use a paid database or a different persistent provider if the deployment must retain data longer. Free web services can also spin down while idle. See [Render's free service limits](https://render.com/docs/free).

## Project layout

- `accounts/`: custom user, authentication, role checks, and demo seed command.
- `editorial/`: newsroom models, domain services, views, forms, migrations, and tests.
- `templates/`: Django-rendered interface.
- `config/`: Django settings and URL configuration.
- `docs/`: architecture, schema, implementation plan, decisions, and available AI prompt record.

See [Architecture](docs/architecture.md), [Schema](docs/schema.md), [Plan](docs/plan.md), [Decisions](docs/decisions.md), and [AI prompts](docs/ai-prompts.md).

## Current status

The existing Render deployment at <https://editorial-workflow-3zxz.onrender.com> predates the Cloudflare Pages deployment setup. Deploy the `main` branch following the steps above to publish the current React frontend and API configuration. See [SUBMISSION.md](SUBMISSION.md) for the existing deployment notes.

Repository: `editorial_workflow_busy_infotech`
