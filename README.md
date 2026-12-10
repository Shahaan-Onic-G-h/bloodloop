# BLOODLOOP

BLOODLOOP is a Django and MySQL academic platform for blood bank coordination. It includes four role-specific dashboards, institution verification, inventory and request workflows, and simulated matching, expiry rescue, emergency coordination, demand forecasting, exchange, rare-donor registry, journey tracking, disaster response, donor passport, and analytics modules. Homepage network counts are illustrative. These features are not validated clinical functionality; see [clinical simulation boundaries](docs/clinical-simulation-notes.md).

See the [BLOODLOOP project report](docs/BLOODLOOP_Project_Report.md) for the project overview, architecture, workflows, verification results, setup, and limitations. A formatted [Word report](docs/BLOODLOOP_Project_Report.docx) is also available.

## Functional development modules

- Blood banks can manage unit-level inventory, safety test records, storage locations, audited corrections, quarantine, request matching, dispatch, and exchange offers.
- Hospitals can create, update, and cancel requests; emergency requests include inventory-first matching and donor contact requests that reveal contact information only after donor consent.
- Donors can manage opt-in preferences, appointments, and emergency contact requests. The application does not determine donor eligibility.
- Administrators have live database-backed dashboards, audit review, and bank-level forecast/camp-recommendation tools.
- Expiry scoring uses remaining shelf life, FEFO position, and available demand evidence. Forecasts compare held-out MAE with a training-mean baseline. Redistribution suggestions are advisory and do not create transfers.
- Cold-chain readings are simulated. Each bank configures component-specific limits from its approved local procedure before alerts are generated.

## Demo data and audit verification

After starting MySQL and applying migrations, run these commands from the project root with the virtual environment active:

```powershell
python manage.py seed_demo_data
python manage.py verify_audit_chain
```

The seed command is idempotent and creates fictional training records: 120 donors, 30 hospitals, and 23 blood banks across South India, including 10 Tamil Nadu cities, with stock across groups and components, historical demand, active request scenarios, appointments, exchange offers, emergency drills, cold-chain excursions, and tracked unit journeys. Training accounts use the local-only password `Demo-Passw0rd!`; usernames include `admin`, `demo_hospital` / `demo_hospital2`, `demo_bank1` / `demo_bank2`, and `demo_donor` / `demo_donor02`. Do not expose these accounts outside a private development machine. The command creates no Django superuser. Create an administrator with `python manage.py createsuperuser` when needed.

Retrain forecasts with `python manage.py retrain_demand_model`. Demo records are excluded by default. `python manage.py retrain_demand_model --include-demo` is for simulation and labels the resulting forecasts as demo-trained; those forecasts are excluded from operational recommendations. A demo administrator can use the included seeded records to explore the workflows immediately after logging in.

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

On first use, the batch file uses an existing `.venv` or `venv` Python environment if present. If neither exists, it creates `.venv`. It installs the Python packages, then runs the startup script. The startup script validates Docker Compose, starts MySQL, waits for MySQL health, checks root authentication, checks Django's application-user database connection, applies migrations, and starts the development server. If it detects a database created by the earlier Phase 1 `auth.User` setup, it runs a one-time migration bridge that preserves the existing superuser and password hash while assigning the BLOODLOOP administrator role.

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

Follow Django's prompts for a username, email address, and password. Superusers automatically receive the BLOODLOOP System Administrator role and can use the admin dashboard and Django admin at <http://127.0.0.1:8000/admin/>. The other self-registration roles are donor, hospital staff, and blood bank staff; hospital and blood bank accounts require administrator verification before they are approved.

### 6. Use the current website

Use **Log in** with a seeded demo account to explore the fictional network, or **Register** to create an account. Institutions remain pending until a system administrator approves them. Dashboard links lead to role-specific coordination modules. Features model workflows for demonstration; they do not make eligibility, compatibility, release, or transfusion decisions. Never use this academic system for patient care.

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

The website login is the account created through registration or `createsuperuser`. It is different from the MySQL database username and password. A superuser created with Django receives the administrator role automatically.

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
