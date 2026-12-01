# System architecture

```mermaid
flowchart LR
  Browser[Bootstrap templates and JavaScript] --> Django[Django views and forms]
  Django --> Services[Atomic domain services]
  API[DRF session API] --> Services
  Services --> MySQL[(MySQL bloodloop_db)]
  Services --> Audit[Audit and notification records]
  Services --> Email[Configured Django email backend]
  Forecast[Retrain management command] --> History[Historical BloodRequest data]
  History --> ML[scikit-learn weekly demand models]
  ML --> ForecastRows[(DemandPrediction records)]
  Django --> OSM[Leaflet and OpenStreetMap tiles]
```

Domain services own state changes and use database transactions and row locks for concurrent inventory, dispatch, receipt, and exchange operations. Views enforce role and tenant ownership and use Django CSRF protection. The REST API uses session authentication and the same service layer for request creation. Database choice is MySQL in normal operation; SQLite is configured for automated tests only.

The forecast command groups request units by week and blood group. It stores a model only when at least eight distinct request weeks exist for that group. Forecasts are advisory and never make clinical decisions.

## Security boundaries

- Public stock search exposes aggregate counts; unit and donor records require authentication and role scoping.
- Donor contact information is absent from public pages and reports. Rare registry search requires verified staff.
- Unit status, reservations, ownership transfers, receipt, appointments, alerts, and notification reads are changed through transactional services.
- Demo rows are marked `is_demo=True` and must not be treated as operational inventory.
