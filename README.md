# TaskFlow — Task Management System

A responsive task and project manager built with **Python, Flask, SQLite and vanilla JavaScript**. Demonstrates REST API design, relational data, secure sessions, CRUD operations, and automated integration tests.

## Features
- Register, sign in and sign out with hashed passwords and CSRF-protected writes.
- Manage projects and their tasks with create/read/update/delete endpoints.
- Track task priority, status and deadlines.
- Search and filter tasks by text, status, priority and project.
- View completion analytics in a responsive dark dashboard.
- Per-account ownership checks for project and task access.

## Run locally
Requires Python 3.11+.

```bash
git clone https://github.com/samveditaaa/TaskFlow.git
cd TaskFlow
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000/**. Register an account, create a project and add tasks.

## Run tests

```bash
python -m unittest -v tests
```

GitHub Actions runs the same tests on every push and pull request.

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/register | Register |
| POST | /api/login | Sign in |
| POST | /api/logout | Sign out |
| GET | /api/me | Current account + CSRF token |
| GET, POST | /api/projects | List, create projects |
| PUT, DELETE | /api/projects/{id} | Update, delete owned project |
| GET, POST | /api/tasks | List, create tasks |
| PUT, DELETE | /api/tasks/{id} | Update, delete owned task |
| GET | /api/summary | Task statistics |

Write endpoints except registration/login require the `X-CSRF-Token` header from authentication. Use JSON request bodies.

## Deployment notes

The `Procfile` provides `gunicorn app:app`. Set a strong unique `SECRET_KEY` environment variable and `HTTPS_ONLY=1` when hosted over HTTPS. The default SQLite database lives on local disk: **ephemeral hosting may erase user data when a service restarts or redeploys**. Use persistent storage or a managed database for a durable public deployment. Add production rate limiting and operational protections before opening registration broadly.

Do not commit `.env`, database files, or user credentials.

## Author
**Samvedita Soumya** — [GitHub](https://github.com/samveditaaa).
