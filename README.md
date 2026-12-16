# E-Commerce CRM Backend Service

Backend REST API for managing e-commerce customer support cases, pre-sales leads, order cancellations, item-level returns, inter-department referrals, and SLA reporting (built against PRD v0.1).

## Tech Stack

- **Framework:** FastAPI (Python 3.12)
- **Database & ORM:** PostgreSQL 16 + SQLAlchemy 2.0 (SQLite supported for zero-setup local tests)
- **Cache:** Redis 7 (published buying guides & FAQ caching with safe local fallback)
- **Auth & Security:** JWT (PyJWT) + bcrypt password hashing + Role-Based Access Control (RBAC)
- **Testing:** pytest + FastAPI TestClient
- **Containerization:** Docker & Docker Compose

## Implemented PRD Coverage

| ID | Feature | Key Endpoints |
| :--- | :--- | :--- |
| CRM-01 | Customer dossier lookup by phone/order + ambiguous link flag | `POST /api/v1/customers`, `GET /api/v1/customers/lookup` |
| CRM-02 | Web & phone cases, unique tracking code, strict public/internal note separation | `POST /api/v1/cases`, `POST /api/v1/cases/{id}/interactions` |
| CRM-03 | Pre-sales consultation, installment credit reference & B2B handoff | `POST /api/v1/leads`, `PATCH /api/v1/leads/{id}` |
| CRM-04 | Versioned buying guides & FAQs with owner, review date & Redis cache | `GET /api/v1/guides`, `POST /api/v1/guides`, `PATCH /api/v1/guides/{id}` |
| CRM-05 | Order cancellation with pre/post-shipment boundary (`under_review_shipped`) | `POST /api/v1/after-sales/cancellations`, `PATCH .../decision` |
| CRM-06 | Item-level returns separating approval, warehouse inspection, and finance refund | `POST /api/v1/after-sales/returns`, `PATCH .../warehouse`, `PATCH .../refund` |
| CRM-07 | Shipment status view & delivery delay complaint workflow | `GET /api/v1/cases/{id}` |
| CRM-08 | Queue assignment, inter-department referrals & wait-time tracking | `PATCH /api/v1/cases/{id}/assign`, `POST /api/v1/cases/{id}/referrals` |
| CRM-09 | Working-hours SLA overdue queue & management KPI summary | `GET /api/v1/reports/overdue`, `GET /api/v1/reports/summary` |
| CRM-10 | RBAC isolation & audit logging on sensitive state transitions | Enforced across all routes + `audit_logs` table |

## Quick Start (Local)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# Seed sample users, orders, and guides
python -m scripts.seed

# Start development server
uvicorn app.main:app --reload
```

Interactive API documentation is available at `http://localhost:8000/docs`.

## Run with Docker Compose (PostgreSQL + Redis)

```bash
docker compose up --build
```

To seed the Postgres database inside the container:

```bash
docker compose exec api python -m scripts.seed
```

## Running Tests

```bash
pytest -v
```

Test suite includes:
- `tests/test_smoke.py`: health, OpenAPI schema, and public guides smoke checks.
- `tests/test_acceptance_scenarios.py`: end-to-end verification of the four PRD acceptance scenarios (pre-sales lead, pre/post-shipment cancellation, partial item return with independent statuses, and overdue delivery complaint with RBAC isolation).

## Sample Seed Accounts

| Role | Email | Password |
| :--- | :--- | :--- |
| Supervisor | `supervisor@mahdiran.local` | `Supervisor123!` |
| CRM Agent | `agent@mahdiran.local` | `Agent123!` |
| Sales | `sales@mahdiran.local` | `Sales123!` |
| Warehouse | `warehouse@mahdiran.local` | `Warehouse123!` |
| Finance | `finance@mahdiran.local` | `Finance123!` |
| Customer | `customer@mahdiran.local` | `Customer123!` |

## Design Notes & ERD

- See `docs/decisions.md` for explicit assumptions addressing open PRD decisions (`CRM-DEC-01` to `CRM-DEC-05`).
- See `docs/erd.dbml` for the relational schema (paste directly into [dbdiagram.io](https://dbdiagram.io)).
![ERD Diagram](docs/erd.png)
