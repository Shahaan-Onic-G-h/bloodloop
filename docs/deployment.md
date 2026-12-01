# Deployment guide

Deploy on a Linux host with MySQL 8 and a supported Python 3.11+ runtime. Do not deploy with SQLite, `runserver`, demo accounts, or the example `.env` values.

## Environment

Set these variables in the host's secret manager or service environment:

- `DJANGO_SECRET_KEY`: long random secret unique to this deployment.
- `DJANGO_DEBUG=False`.
- `DJANGO_ALLOWED_HOSTS`: comma-separated hostnames served by this instance.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated HTTPS origins used by browsers.
- `DB_ENGINE=mysql`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`.
- `ADMIN_EMAIL` for contact form delivery.

With `DEBUG=False`, the settings require a non-default secret and enable HTTPS redirects, secure session/CSRF cookies, HSTS, and a strict referrer policy. Terminate HTTPS at a trusted reverse proxy and forward the HTTPS scheme correctly.

## Build and start

```sh
python -m venv venv
. venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
gunicorn config.wsgi:application --workers 3 --bind 127.0.0.1:8000
```

Provision MySQL separately and grant the application account only the required privileges on `bloodloop_db`. Schedule `send_expiry_alerts` daily and run `retrain_demand_model` when enough real request history has accumulated. Configure SMTP in Django settings for email delivery; the default console backend is for development.

Keep uploaded media and database backups outside the public static directory. Restrict backup access, protect donor personal data, and rotate secrets if the host or repository is exposed.
