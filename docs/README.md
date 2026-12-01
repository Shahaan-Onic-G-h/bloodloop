# Developer setup (Windows and VS Code)

1. Install Python 3.11+, MySQL 8+, VS Code, and the VS Code Python extension.
2. Open this repository in VS Code. Use **Terminal → New Terminal** and run:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

3. In MySQL Workbench, open `setup_mysql.sql`. Replace its password placeholder with a strong private password, then execute it. Set the same password and a private `DJANGO_SECRET_KEY` in `.env`.
4. Run the following from the project root:

   ```powershell
   python manage.py makemigrations
   python manage.py migrate
   python manage.py seed_demo
   python manage.py createsuperuser
   python manage.py runserver
   ```

5. Open <http://127.0.0.1:8000/>. The database user needs privileges on `bloodloop_db`.

Use `DB_ENGINE=sqlite` for tests only. The supplied CI workflow uses SQLite and still installs `mysqlclient` to verify the complete dependency set.

## Demo accounts

`demo_bank1`, `demo_bank2`, `demo_hospital`, `demo_donor`, and `demo_admin` use `Demo-Passw0rd!`. These accounts and their generated records are demonstration-only and carry `is_demo=True`. `demo_admin` is a BLOODLOOP role account; use the account created by `createsuperuser` for Django's `/admin/` site.

Do not use demo credentials in production. Demo data is created only by `seed_demo`.
