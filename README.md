# BLOODLOOP

**An intelligent blood bank coordination system for donors, hospitals, and verified blood banks.**

BLOODLOOP is a Django 5 project for donors, hospitals, blood banks, and administrators. It records inventory, test results, requests, dispatches, receipts, donor appointments, exchanges, emergency coordination, notifications, and reports.

**Clinical safety:** BLOODLOOP provides operational suggestions and records. Qualified medical staff decide donor eligibility, testing, compatibility, release, and transfusion. Forecasts and stock matches are advisory only.

## Features

- Blood unit inventory, required safety test records, disposal reasons, and a unit journey timeline.
- Hospital requests, bank-reviewed matches, tracked dispatches, per-unit receipt, and inter-bank exchange.
- Donor profiles, appointment requests, donation camps, history, and downloadable donation records.
- Opt-in rare donor registry with staff verification and emergency notifications.
- Leaflet maps, regional stock views, audit logs, in-app/email notifications, CSV/PDF reports, and paginated REST API.
- Per-group demand forecasts trained from request history; insufficient histories are shown as insufficient data.

## Tech stack

Python 3.11+, Django 5, Django REST Framework, MySQL 8 with mysqlclient, Bootstrap 5, Chart.js, Leaflet/OpenStreetMap, scikit-learn, pandas, joblib, and ReportLab.

## Screenshots

_Screenshots will be added here._

## Windows quick start

1. Install Python 3.11 or newer, MySQL 8, Git, and Visual Studio Code with the Python extension.
2. Open this folder in VS Code. In its PowerShell terminal:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

3. In MySQL Workbench, run `setup_mysql.sql` to create `bloodloop_db` and the `bloodloop_user` database account. Replace the SQL password placeholder with a private password before running it.
4. Open `.env`. Set a private random `DJANGO_SECRET_KEY`, set `DB_PASSWORD` to the same MySQL password, and check the database connection values. Keep `.env` private; it is ignored by Git.
5. Initialize the database and start the app:

   ```powershell
   python manage.py makemigrations
   python manage.py migrate
   python manage.py seed_demo
   python manage.py createsuperuser
   python manage.py runserver
   ```

6. Open <http://127.0.0.1:8000/>. The admin site is at `/admin/`.

The demo accounts are `demo_bank1`, `demo_bank2`, `demo_hospital`, `demo_donor`, and `demo_admin`; each uses `Demo-Passw0rd!`. Demo-generated records have `is_demo=True`. The demo administrator exercises the BLOODLOOP dashboard and is not a Django superuser. Create the site administrator with `createsuperuser`; demo accounts are for local demonstration only.

SQLite is available for tests only. Do not use it for a deployed instance:

```powershell
$env:DB_ENGINE = "sqlite"
python manage.py test tests
```

## Medical safety

BLOODLOOP supports coordination only. Qualified medical professionals make all clinical decisions, including donor eligibility, testing, blood compatibility, unit release, and transfusion.

## Operations

- `python manage.py send_expiry_alerts` sends idempotent daily notices based on the configured expiry window.
- `python manage.py retrain_demand_model` trains per-group weekly forecasts when at least eight weeks of request history exist. Otherwise it records “insufficient data.”
- API and permission details are in [docs/api.md](docs/api.md).
- Database relationships are in [docs/er-diagram.md](docs/er-diagram.md).
- Production setup is in [docs/deployment.md](docs/deployment.md).

See [docs/README.md](docs/README.md) for the local workflow, [docs/architecture.md](docs/architecture.md) for design, and [docs/test-plan.md](docs/test-plan.md) for verification coverage.
