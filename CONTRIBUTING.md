# Contributing to MedVantage ZA

Thank you for contributing to **MedVantage ZA**, an open-source South African Medical Practice Management ERP & Practice Intelligence platform.

## Security & POPIA Reminder
- **Never commit real patient data (PHI/PII)**, real South African ID numbers, real medical scheme membership numbers, or live EDI switch credentials.
- All fixtures, tests, and demo seeds must strictly use **synthetic data**.
- Follow HPCSA Booklet 9 (append-only signed clinical records) and HPCSA Booklet 20 (deterministic, transparent AI assist) principles when modifying clinical or auditing modules.

## Development Workflow
1. Fork the repository and create a feature branch (`git checkout -b feat/your-feature`).
2. Run backend tests:
   ```bash
   cd apps/api && uv venv && uv pip install -e ".[dev]" && .venv/bin/pytest -v
   ```
3. Run frontend typecheck & build:
   ```bash
   cd apps/web && pnpm install && pnpm typecheck && pnpm build
   ```
4. Open a pull request describing the South African healthcare workflow, coding rule, specialty pack, or intelligence capability added.
