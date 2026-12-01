# REST API

The API is rooted at `/api/`, uses Django REST Framework session authentication, requires an authenticated user, and paginates list responses with a page size of 25. Use the browser session and CSRF token for state-changing requests. API request creation is restricted to verified hospital accounts and uses the same service as the web form.

| Endpoint | Methods | Scope |
|---|---|---|
| `/api/stock/` | GET | Bank: own units; hospital: units matched to its requests; donor: own donations; admin: network units |
| `/api/units/` | GET | Same unit scope as `/api/stock/` |
| `/api/requests/` | GET, POST | Hospital: own requests and create; bank: matched requests; donor: none; admin: network |
| `/api/notifications/` | GET | Current user only |
| `/api/notifications/<id>/read/` | POST | Marks only the current user's notification read |

Request creation accepts `blood_group`, `component`, `units_requested` (1–100), `needed_by`, `urgency` (`routine`, `urgent`, or `emergency`), and optional `notes`. Hospital identity, request status, and timestamps are assigned by the server. Unit responses omit donor personal details.

List responses use DRF's standard `count`, `next`, `previous`, and `results` pagination envelope. Session-authenticated POSTs require a valid CSRF token.
