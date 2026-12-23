# MedVantage ZA — South African Medical Practice Management ERP & Revenue Intelligence

Full-stack **Python (FastAPI + SQLAlchemy 2.0 + PostgreSQL/SQLite)** and **React (Next.js 15 App Router + TypeScript + Tailwind + Recharts)** platform combining a multi-niche South African Medical Practice Management ERP with a Practice Intelligence & Revenue Optimisation Engine.

## Key Capabilities
- **Executive Intelligence Dashboard**: Multi-dimensional filters (date range, granularity, branch, practitioner, medical scheme, category), historical comparisons, non-double-counted revenue exposure buckets, Excel (`.xlsx`), CSV & Print-PDF exports.
- **12-Rule Deterministic Revenue Leakage Engine**: Automated audit across unbilled consults, unsubmitted invoices, rejected/partial/underpaid claims, unallocated receipts, overdue co-payments, incomplete SA coding, 120-day cutoff deadlines, bank/remittance discrepancies, unauthorised discounts/write-offs, and duplicate invoices.
- **Medical Aid Claims Intelligence & Pluggable EDI Switch Gateway**: Live Member Benefit Validation (MBV), Real-Time Claim Checking (RTCC), scheme rejection & SLA turnaround matrix, 120-day statutory cutoff radar, PMB exception flagging, and pluggable adapters (`SIMULATOR`, `HEALTHBRIDGE`, `MEDISWITCH`, `MEDIKREDIT`).
- **Debtor Management & Collections (`0 / 30 / 60 / 90 / 120 / 180+ days`)**: Segmented by Medical Aid, Patient, Co-Payments & Corporate/COIDA, authorised WhatsApp payment links, payment arrangements & bank reconciliation.
- **Appointment & Capacity Intelligence**: Live Waiting Room Kanban, no-show/cancellation revenue loss, day×time-block utilisation heatmap, revenue/consultation hour & 7-day demand forecast.
- **Inventory, Dispensary & Procedure Costing**: NAPPI stock, near-expiry & wastage in ZAR, SAPC Schedule 5/6 register, supplier price comparison savings & true procedure profitability from BOM consumable costs.
- **Practice Profitability & Cash Flow**: Strict separation of accrual operating profit vs actual bank cash flow, break-even analysis, budget vs actual, 90-day cash flow forecast, locum/partner fee splits & Xero/Sage/QuickBooks readiness.
- **AI Practice Auditor (POPIA & HPCSA Booklet 20 Safe)**: Deterministic findings & narrative daily/weekly/monthly briefings with zero raw PHI exposed.
- **Core SA Practice OS**: SA 13-digit ID Luhn validator, Modular Specialty EMR (GP SOAP, Interactive Dental FDI Odontogram, Optometry Refraction Grid, HPCSA Booklet 9 append-only signing), SA Claim Scrubber (ICD-10-ZA MIT, V/W/X/Y external cause rules, SA modifiers, 15% VAT dual-ledger).
- **Standalone CSV Mapping & Customer Package Studio**: Ingest external PMS CSV exports with column mapping & duplicate detection, toggle ERP modules & 10 BHF Specialty Niche Packs per client, plus Billing Bureau multi-practice switching and POPIA Break-Glass audit logging.

## Quick Start
```bash
# Backend API (http://localhost:8010 | Swagger: http://localhost:8010/docs)
cd apps/api && uv venv && uv pip install -e ".[dev]" && .venv/bin/uvicorn app.main:app --reload --port 8010

# Frontend Web (http://localhost:3000)
cd apps/web && pnpm install && pnpm dev

# Production PostgreSQL 16 + Redis + API + Web
docker compose up -d
```

## POPIA & Synthetic Data Notice
All seeded demo data in this repository is **100% synthetic** (generated South African Luhn IDs, fictional patients, and synthetic financials). Never commit real patient health information (PHI) or live medical scheme switching credentials.

## License
Released under the [MIT License](LICENSE). Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
