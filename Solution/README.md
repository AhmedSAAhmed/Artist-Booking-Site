# Fyyur

Fyyur is a Flask and PostgreSQL app for finding artists and venues and booking shows. Artist and venue profiles include performance history and links to upcoming bookings.

## Local setup

Use Python 3.12 and a running PostgreSQL server. Create an empty database named `fyyur` and use a PostgreSQL role that can create tables and apply schema migrations in that database.

From the repository root, change into `Solution` and install the dependencies. The first time you set up the app, copy `.env.example` to `.env`.

```powershell
cd Solution
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

In Bash, use the POSIX virtual environment path.

```bash
cd Solution
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -c "import secrets; print(secrets.token_hex(32))"
```

Edit `Solution/.env` with your PostgreSQL credentials and paste the generated value after `SECRET_KEY=`. Keep this file private. Settings provided by your environment take precedence.

Then apply the migrations and start Flask from `Solution` using the virtual environment's Python.

```powershell
.\.venv\Scripts\python.exe -m flask --app app db upgrade
.\.venv\Scripts\python.exe -m flask --app app run
```

In Bash, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

Open [Fyyur at port 5000](http://127.0.0.1:5000/). The templates use the assets in `static/`. Add `--debug` to the Flask run command if you want the development debugger and reloader.

Use a stable, private `SECRET_KEY` across deployments so form tokens and sessions stay valid. Percent-encode reserved characters in the database username or password when building `DATABASE_URL`.

When upgrading an existing database, review duplicate venue locations, duplicate bookings, and blank required profile fields before applying revision `c8bd9db86a02`. The migration rejects those rows until they are resolved.

## Project layout

| Path | Responsibility |
| ---- | -------------- |
| `app.py` | Flask routes, form handling, and template responses |
| `config.py` | Environment-based database and session configuration |
| `forms.py` | Artist, venue, and show fields and validators |
| `models.py` | SQLAlchemy models, relationships, and shared queries |
| `migrations/` | Alembic database revisions |
| `templates/` and `static/` | Jinja pages and browser assets |

## Verify the app

- Create an artist and a venue, then find each by searching for part of its name.
- Submit a form without a required field and check that the page displays the validation error.
- Create an upcoming show, follow its venue link from the artist profile, and check that the venue profile displays the same booking in its upcoming section.
