# BLOODLOOP

BLOODLOOP is a Django and MySQL project for blood bank coordination. This repository currently contains the Phase 1 local-development foundation: a public landing page and Django's built-in admin. The donor, hospital, inventory, dispatch, forecasting, and emergency workflows shown or described in project materials are planned features, not working workflows in this release. The homepage's network counters are illustrative; it is not connected to live inventory.

## Download and install on Windows

### Requirements

- Windows 10 or 11
- Python 3.11 or newer, with the Python launcher (`py`)
- Docker Desktop, running with its Linux container engine
- Git (optional if you download a ZIP)

### 1. Download the project

Choose one method:

**Git:** Open PowerShell and run:

```powershell
git clone https://github.com/Shahaan-Onic-G-h/bloodloop.git
cd bloodloop
```

**ZIP:** Open the [BLOODLOOP GitHub repository](https://github.com/Shahaan-Onic-G-h/bloodloop), select **Code → Download ZIP**, extract the archive, and open PowerShell in the extracted `bloodloop` folder.

Make sure the terminal is in the project root. It should contain `manage.py`, `docker-compose.yml`, and `requirements.txt`. In File Explorer, use **Open in Terminal** from that folder if needed.

### 2. Configure local environment values

Create your private environment file:

```powershell
Copy-Item .env.example .env
notepad .env
```

In `.env`, replace the three `replace-...` values with your own local values:

- `DJANGO_SECRET_KEY`: a long random Django secret. Generate one with `py -c "import secrets; print(secrets.token_urlsafe(50))"` and paste the output into the file.
- `DB_PASSWORD`: a password for the BLOODLOOP application account.
- `MYSQL_ROOT_PASSWORD`: a separate password for the local MySQL root account.

Keep the other database values as shown for the default Windows Docker setup: database `bloodloop_db`, user `bloodloop_user`, host `127.0.0.1`, and port `3306`. Save `.env` and close Notepad. The application password and root password are used by Docker to initialize MySQL; Django reads the application password from the same file. Keep `.env` private. It is excluded from Git.

The `.env.example` file contains placeholders only. Do not commit `.env`, paste its contents into a public issue, or use development credentials in a production deployment.

### 3. Check Docker Desktop and port 3306

Open Docker Desktop and wait until it reports that the engine is running. BLOODLOOP's MySQL container uses Windows host port `3306`.

If a locally installed MySQL service named `MySQL80` is using that port, open **PowerShell as Administrator** and stop it for the BLOODLOOP session:

```powershell
Stop-Service -Name MySQL80
```

If you keep another MySQL server running on port 3306, the BLOODLOOP launcher will stop and report the port conflict. The launcher does not stop unrelated services automatically.

### 4. Install dependencies and start BLOODLOOP

From the project root, run:

```powershell
.\run_windows.bat
```

On first use, the batch file uses an existing `.venv` or `venv` Python environment if present. If neither exists, it creates `.venv`. It installs the Python packages, then runs the startup script. The startup script validates Docker Compose, starts MySQL, waits for MySQL health, checks root authentication, checks Django's application-user database connection, applies migrations, and starts the development server.

Keep this terminal open while using the website. Open:

- Homepage: <http://127.0.0.1:8000/>
- Django admin: <http://127.0.0.1:8000/admin/>

The server is for local development. It binds to `127.0.0.1`, so it is not intended to be exposed to the public internet.

### 5. Create your admin login

No admin account is created automatically. While the server is running, open a second terminal in the project folder and run:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

If you already have a `venv` folder instead of `.venv`, use:

```powershell
.\venv\Scripts\python.exe manage.py createsuperuser
```

Follow Django's prompts for a username, email address, and password. Then sign in at <http://127.0.0.1:8000/admin/>. This is Django's built-in admin; the current Phase 1 release has no BLOODLOOP inventory or donor records registered there.

### 6. Use the current website

The homepage navigation scrolls to sections of the landing page. **Staff login** opens Django admin. The **Request access** link jumps to the footer; it does not submit a request. The four role cards and intelligence section explain the planned product direction. They do not represent active donor, hospital, or bank workspaces, live stock, medical advice, or clinical decisions.

## Everyday start and stop

Start Docker Desktop and ensure port 3306 is free, then run from the project folder:

```powershell
.\run_windows.bat
```

Press **Ctrl+C** in the server terminal to stop Django. To stop the MySQL container while retaining its data, run:

```powershell
.\stop_bloodloop.ps1
```

Run `run_windows.bat` again the next time you want to use BLOODLOOP. MySQL data is stored in the persistent Compose volume `bloodloop_bloodloop_mysql_data` and survives a normal stop. Avoid `docker compose down -v` unless you intentionally want to erase the database.

## Troubleshooting

### Docker is unavailable

Start Docker Desktop, wait for the engine to be ready, then retry `run_windows.bat`. Check Docker with:

```powershell
docker info
```

### Port 3306 is already in use

The launcher identifies the process using the port. If it is the local `MySQL80` service, stop it from an Administrator PowerShell as described above. Do not stop an unfamiliar service without checking what it is.

### MySQL does not become healthy

Check the service and its logs:

```powershell
docker compose ps
docker compose logs mysql
```

If you changed database passwords in `.env` after MySQL was initialized, the existing data volume still has its original initialized accounts. Do not remove the volume casually; resetting it permanently deletes the local database contents.

### Django reports access denied

Confirm `.env` has matching `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST=127.0.0.1`, and `DB_PORT=3306`. Confirm Docker MySQL is published on port 3306 and that another Windows MySQL service is not occupying it. Then rerun `run_windows.bat`.

### Port 8000 is already in use

Stop the other Django server with **Ctrl+C** before starting BLOODLOOP again.

### Admin login fails

The website admin login is the superuser you create with `createsuperuser`. It is different from the MySQL database username and password.

## Linux development

Install Python 3.11+, Docker Engine, and the Docker Compose plugin. Copy `.env.example` to `.env`, edit the placeholder values as described above, then from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
docker compose up -d mysql
python manage.py check --database default
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

## Project layout

```text
BLOODLOOP/
├── apps/core/             # Current public homepage
├── config/                # Django settings, URL routing, ASGI and WSGI
├── docs/                  # Project documentation and future feature specification
├── docker-compose.yml     # Local MySQL 8.4 service and persistent volume
├── manage.py
├── requirements.txt
├── .env.example           # Safe template; copy to ignored .env and edit
├── run_windows.bat        # Windows install/start entry point
├── start_bloodloop.ps1    # Windows health checks, migrations, and dev server
└── stop_bloodloop.ps1     # Stops only the Compose MySQL service
```

## Safety and production

BLOODLOOP is an academic development starter, not a validated clinical system. Qualified professionals must make donor eligibility, testing, compatibility, storage, release, and transfusion decisions. Do not use the illustrative homepage data for operational decisions. Before any production deployment, implement and test the missing workflows, review security and privacy requirements, use production-grade secrets and hosting, configure HTTPS and backups, and complete clinical and regulatory review.
