# Entity relationships

Application tables below use explicit snake_case `db_table` names. Django's built-in auth, permission, session, and admin log tables are managed by Django.

```mermaid
erDiagram
  users ||--o| blood_banks : owns
  users ||--o| hospitals : owns
  users ||--o| donor_profiles : owns
  users ||--o{ blood_units : donates
  users ||--o{ audit_logs : performs
  users ||--o{ notifications : receives
  users ||--o{ rare_donor_registry : opts_in
  users ||--o{ donation_appointments : books
  users ||--o{ emergency_events : creates
  blood_banks ||--o{ blood_units : stores
  blood_banks ||--o{ donation_camps : hosts
  blood_banks ||--o{ exchange_offers : offers
  blood_banks ||--o{ exchange_requests : requests
  blood_banks ||--o{ blood_dispatches : sends
  hospitals ||--o{ blood_requests : creates
  hospitals ||--o{ blood_dispatches : receives
  blood_units ||--o{ inventory_movements : tracks
  blood_units ||--o{ blood_tests : tests
  blood_units ||--o| blood_disposals : discards
  blood_requests ||--o{ request_matches : matches
  blood_units ||--o| request_matches : reserves
  blood_requests ||--o{ blood_dispatches : fulfills
  blood_dispatches ||--o{ blood_dispatch_items : contains
  blood_dispatches ||--o| blood_receipts : receives
  blood_receipts ||--o{ blood_receipt_items : records
  blood_units ||--o{ blood_dispatch_items : shipped
  blood_units ||--o{ blood_receipt_items : received
  blood_units ||--o{ journey_events : records
  exchange_offers ||--o{ exchange_offer_items : offers
  blood_units ||--o| exchange_offer_items : listed
  exchange_offers ||--o{ exchange_requests : attracts
  donation_camps ||--o{ donation_appointments : schedules
  blood_banks ||--o{ donation_appointments : reviews
  blood_units ||--o{ expiry_alerts : alerts
```

Tables: `users`, `contact_messages`, `blood_banks`, `hospitals`, `donor_profiles`, `rare_donor_registry`, `blood_units`, `inventory_movements`, `blood_tests`, `blood_disposals`, `blood_requests`, `request_matches`, `blood_dispatches`, `blood_dispatch_items`, `blood_receipts`, `blood_receipt_items`, `journey_events`, `exchange_offers`, `exchange_offer_items`, `exchange_requests`, `audit_logs`, `notifications`, `emergency_events`, `donation_camps`, `donation_appointments`, `demand_predictions`, `system_settings`, and `expiry_alerts`.
