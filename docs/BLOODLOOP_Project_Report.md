# BLOODLOOP: Blood Bank Coordination and Management Platform

**Academic project report**  
**Project:** BLOODLOOP  
**Application type:** Django web platform with MySQL  
**Prepared:** 6 December 2026  
**Student:** ______________________________  
**Institution / course:** ______________________________

## Abstract

BLOODLOOP is an academic web application for coordinating blood banks, hospitals, donors, blood inventory, donations, and blood requests. It combines a Django backend, a MySQL database, responsive Bootstrap 5 pages, and supporting JavaScript interfaces. The platform provides role-specific workflows for administrators, blood bank staff, hospital staff, and donors. It also contains advisory tools for expiry risk, demand forecasting, stock redistribution, emergency donor contact, cold-chain alert simulation, and donation-camp planning.

The project focuses on traceable inventory operations, role-scoped access, and explicit separation of fictional demonstration data from operational records. Its advanced features support planning and demonstration only. They are not clinically validated, do not establish donor eligibility, and do not authorize blood issue or transfusion. Testing of the current codebase completed with 48 passing Django tests; Compose validation, Django checks, MySQL authentication, migration consistency, and a local HTTP check also passed during development verification.

## 1. Introduction

Blood banks and hospitals need timely information about available blood products, requests, expiry dates, and transfer decisions. When these processes are managed across disconnected records, staff may have difficulty identifying suitable available stock, tracking expiry risk, and coordinating urgent requests. BLOODLOOP provides a single academic coordination interface for these workflows.

The project is designed as a local development platform. It demonstrates how a web application can combine role-based user experiences, transactional database workflows, advisory analytics, and audit records while keeping qualified staff responsible for clinical decisions.

## 2. Problem statement

The project addresses a software coordination problem: staff need a structured way to record blood-bank inventory, hospital requests, donation activity, and stock movement while limiting access to sensitive records. A static landing page or isolated spreadsheet does not provide a unified workflow, clear ownership, or an application-level history of important actions.

BLOODLOOP addresses this by storing the coordination data in MySQL and exposing it through Django-authenticated workflows. It is not a replacement for a blood bank information system, laboratory information system, clinical testing, or institution-approved procedures.

## 3. Objectives

- Provide secure registration, login, logout, and role-specific dashboards.
- Support bank, hospital, donor, request, donation, inventory, and stock-exchange workflows.
- Validate inventory transitions and prevent negative or invalid stock operations.
- Keep donor contact information private until the donor accepts a contact request.
- Offer explainable planning tools for expiry, demand, redistribution, emergencies, and camp locations.
- Mark fictional data and simulated measurements so they are not mistaken for live operational data.
- Record important actions in a tamper-evident, hash-chained application audit log.
- Provide a repeatable local Windows development setup using Docker MySQL.

## 4. Scope and user roles

| Role | Main responsibilities in the application |
|---|---|
| System Administrator | Manage accounts and institutional verification; inspect platform summaries and audit activity; access administrative planning screens. Django superusers receive administrator access. |
| Blood Bank Staff | Maintain bank profile and inventory, record collection and safety workflow information, respond to requests, and participate in stock exchange workflows. |
| Hospital Staff | Maintain hospital profile, create and manage blood requests, and initiate emergency inventory and donor-contact matching. |
| Donor | Maintain donor profile and contact preferences, manage appointments, and respond to emergency contact offers. |

The scope is academic and local-development oriented. It does not include validated production deployment, integration with hospital or laboratory systems, clinical test results, electronic identity verification, regulatory approval, or automated clinical authorization.

## 5. Technology and architecture

| Layer | Technology and use |
|---|---|
| User interface | Django HTML templates, HTML, CSS, JavaScript, and Bootstrap 5 for responsive pages and dashboards. |
| Application server | Python and Django for authentication, permissions, form validation, domain services, and server-rendered workflows. Django REST Framework provides session-authenticated API endpoints. |
| Database | MySQL 8.4 in Docker Compose, configured for `utf8mb4` and backed by a persistent Compose-managed volume. |
| Forecasting | Scikit-learn regression models trained from historical request records; forecasts are stored with evaluation metadata. |
| Charts and maps | Chart.js for dashboard charts; Leaflet and OpenStreetMap for map-based views where configured. |
| Development tools | Docker Desktop, Docker Compose, Python virtual environment, Windows batch and PowerShell startup scripts. |

Requests reach Django views and forms, which enforce authentication, role, and ownership checks. Domain services perform state changes within database transactions and write audit events where applicable. The application uses the MySQL database configured in the local environment. Demo records are marked and excluded from operational summaries and recommendations.

## 6. Main modules and workflows

### 6.1 Accounts and access control

The platform supports four application roles and separate dashboard entry points. Login and logout use Django authentication. Views and APIs require authentication by default, with role checks on restricted operations. Institution accounts require administrator verification before approved workflows are available. A Django superuser has system-administrator access.

### 6.2 Inventory and requests

Blood units are tracked as individual records with blood group, component, collection and expiry dates, quantity, storage location, ownership, and status. Inventory services validate state changes, record safety-related workflow data, and use transactional operations for reservations and stock movement. Hospitals create and manage requests; blood banks review requests and perform approval-dependent fulfillment or exchange actions.

### 6.3 Donations and donor privacy

Donors can manage profile information, preferences, and appointment workflows. Emergency matching can identify opted-in donor contact candidates, but contact details remain masked until the donor accepts the request. The software does not decide whether an individual is medically eligible to donate; that assessment belongs to qualified staff at the time of donation.

### 6.4 Expiry-risk and FEFO planning

The expiry view ranks available, non-demo inventory using first-expiry-first-out (FEFO) ordering. A risk score combines remaining shelf life with available demand evidence. When demand history is absent, the displayed score is explicitly limited to shelf-life evidence. The score is an advisory prioritization aid, not a clinical release or disposal rule.

### 6.5 Demand forecasting

The forecasting command groups historical requests by blood bank, blood group, component, and week. It requires a minimum quantity of observed history before training and compares held-out mean absolute error (MAE) with a training-mean baseline. Forecasts are advisory. Demo records are excluded by default; forecasts trained using demo records are flagged and excluded from other recommendations.

### 6.6 Redistribution recommendations

The redistribution screen identifies potential source surplus and target shortage locations using forecast or historical request evidence. It estimates compatibility, straight-line distance, travel time, and transport cost using documented illustrative assumptions. It creates recommendations only; it does not move stock. Existing exchange workflows and human approval remain necessary.

### 6.7 Emergency matching

Emergency matching checks available inventory before donor candidates. Inventory candidates are ranked using conservative product/group planning rules and practical availability. Donor candidates are ranked using contact opt-in, availability, group, and location information. Hospital staff request contact through the application; donors can accept or decline, and contact details are shown only after acceptance. The application does not conduct clinical donor screening.

### 6.8 Cold-chain simulation

Staff can configure component-specific alert limits based on their institution’s approved local procedure and record readings. The application’s generated readings are labelled simulated. The application intentionally does not prescribe default clinical temperature limits. Alerts can lead to quarantine workflows; a release requires the relevant documented review checks.

### 6.9 Donation-camp recommendations

The camp-planning screen uses forecast shortage evidence to rank candidate locations and dates. The output is a planning suggestion, not a claim of measured community need or a substitute for local operational planning.

### 6.10 Audit trail

Important application actions are written to an append-only, hash-chained audit log. A verification command checks the sequence and detects changes to stored records. Hash chaining provides application-level tamper evidence; it cannot prevent a privileged database administrator from rewriting the entire chain. Backups and restricted database access are still required.

## 7. Data integrity, security, and privacy

The application keeps database credentials and Django secrets in a local `.env` file, which is excluded from Git. The `.env.example` file provides placeholders. The Docker MySQL service persists data in its named Compose volume. The application account is scoped to the `bloodloop_db` database.

Role and ownership checks protect management screens and APIs. Django’s CSRF protections and session authentication are used for browser workflows. Public views expose only intended aggregate or directory information; donor contact data is restricted. Inventory transitions are validated in application services to reduce invalid states and negative inventory. The demo-data command creates fictional records and labels them for separation from operational records.

These controls are appropriate for a development project, not a production security certification. Production use would require a formal threat model, privacy and access review, secure deployment configuration, monitoring, backup/restore exercises, and independent testing.

## 8. Installation and operation

The project includes detailed Windows setup instructions in `README.md`. In brief:

1. Install Git, Python 3.11 or newer, and Docker Desktop.
2. Download or clone the BLOODLOOP repository.
3. Copy `.env.example` to `.env` and provide private local values for the Django secret and MySQL passwords.
4. Ensure Docker Desktop is running and host port 3306 is available.
5. Run `run_windows.bat` from the project root. It checks Docker and Compose, starts MySQL, waits for health, tests database access, activates or creates the virtual environment, applies migrations, and starts Django.
6. Create an administrator account in a second terminal with `python manage.py createsuperuser` (or the virtual-environment Python executable).
7. Open `http://127.0.0.1:8000/` and sign in. Stop the web server with Ctrl+C; use `stop_bloodloop.ps1` to stop the MySQL service while retaining its data.

The demo command is `python manage.py seed_demo_data`. It creates clearly marked fictional examples. It does not create a superuser. The standard test command is `python manage.py test tests`.

## 9. Verification results

The current development verification recorded the following results:

| Check | Result |
|---|---|
| Django automated suite | 48 tests passed. |
| Docker Compose configuration | Valid. |
| MySQL container health | Healthy. |
| MySQL root authentication | Passed. |
| MySQL application-user authentication | Passed against `bloodloop_db`; grants are scoped to that database. |
| Django system check | No issues reported. |
| Migration consistency | No model migration changes pending; migration check passed. |
| Audit-chain verification | Passed for the local chain at verification time. |
| Local homepage response | HTTP 200 from `http://127.0.0.1:8000/`. |

The test runner required temporary root credentials in its command process to create an isolated MySQL test database. Those values were not saved to `.env`, and the normal application account’s grants were not expanded.

## 10. Limitations and future work

BLOODLOOP is an academic simulation and must not be used to make real-world clinical decisions. The compatibility logic covers only conservative ABO/RhD planning cases and omits antibody screening, serology, crossmatching, patient identity checks, product-specific nuances, and local policy. A qualified professional must assess donors and approve all clinical actions. Public component guidance from [Australian Red Cross Lifeblood](https://www.lifeblood.com.au/health-professionals/products/component-compatibility) and donor-selection guidance from [JPAC](https://www.transfusionguidelines.org/export/dsg/dsg-wb-pdf/203/68/01/dsg-wb_203_68_01.pdf) inform the simulation boundaries; institutions must follow applicable local standards.

Forecast quality depends on the quantity and quality of recorded request history. The redistribution model uses straight-line distance and illustrative transport assumptions, and it does not account for road routing, traffic, validated cold-chain duration, or contractual cost data. Cold-chain readings are simulated unless manually entered, and thresholds must come from a separately approved local procedure. The audit hash chain is not protected from privileged database-level rewriting.

Future work should include usability testing with representative users, broader automated security and API tests, role-specific acceptance testing, operational backups and restoration, validated road-route and cost data, configurable institution policies, deployment hardening, privacy review, and a clinical/regulatory review before any real-world use. Any production clinical integration must preserve qualified human review and undergo formal validation.

## 11. Conclusion

BLOODLOOP turns a blood-bank coordination landing page into a working academic management platform built on the existing Django and MySQL architecture. It supports role-specific accounts and dashboards, inventory and request workflows, donor-controlled emergency contact, advisory forecasting and redistribution, simulated cold-chain monitoring, camp planning, and verifiable audit records. The current implementation is supported by an automated test suite and a repeatable local development setup. Its outputs remain planning aids; the platform is not a clinically validated system.

## References

1. Australian Red Cross Lifeblood. “Component compatibility.” https://www.lifeblood.com.au/health-professionals/products/component-compatibility
2. Joint UK Blood Transfusion and Tissue Transplantation Services Professional Advisory Committee (JPAC). “Whole Blood and Component Donor Selection Guidelines.” https://www.transfusionguidelines.org/export/dsg/dsg-wb-pdf/203/68/01/dsg-wb_203_68_01.pdf
3. Django Software Foundation. “Django documentation.” https://docs.djangoproject.com/
4. Docker, Inc. “Docker Compose documentation.” https://docs.docker.com/compose/
5. Oracle. “MySQL 8.4 Reference Manual.” https://dev.mysql.com/doc/refman/8.4/en/
6. Scikit-learn developers. “scikit-learn documentation.” https://scikit-learn.org/stable/

