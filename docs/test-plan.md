# Test plan

Run the suite against the in-memory test database:

```powershell
$env:DB_ENGINE = "sqlite"
$env:DJANGO_SECRET_KEY = "local-test-only-secret"
python manage.py check
python manage.py test tests
```

The test package covers:

- Registration, institutional verification, and role isolation.
- Inventory status transitions, required passed tests before release, expiry checks, audit movements, and cross-bank isolation.
- Dispatch reservation, approval, per-unit hospital receipt, and ownership-scoped journey tracking.
- Exchange approval, atomic bank ownership transfer, and exchange history.
- Appointments, emergency broadcast, notification ownership, reporting/API access, and data validation.
- URL permissions across anonymous, donor, hospital, blood-bank, and administrator roles, plus tenant isolation.

The tests use clearly marked fixture objects created in the test database. Do not run tests with a production database configuration.
