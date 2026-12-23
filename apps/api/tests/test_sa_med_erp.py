from __future__ import annotations

from datetime import date
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import AsyncSessionLocal, init_db
from app.core.sa_utils import generate_valid_sa_id, validate_sa_id
from app.main import app
from app.seeds.seed_sa_data import seed_database


@pytest.fixture(scope="module", autouse=True)
async def setup_db():
    await init_db()
    async with AsyncSessionLocal() as session:
        await seed_database(session)


def test_sa_id_luhn_validator():
    valid_id = generate_valid_sa_id(date(1988, 6, 14), gender="F", citizen=True, seq=321)
    parsed = validate_sa_id(valid_id)
    assert parsed["valid"] is True
    assert parsed["date_of_birth"] == "1988-06-14"
    assert parsed["gender"] == "F"
    assert parsed["citizenship"] == "SA Citizen"

    bad = validate_sa_id(valid_id[:-1] + str((int(valid_id[-1]) + 1) % 10))
    assert bad["valid"] is False


@pytest.mark.asyncio
async def test_full_sa_mpms_and_intelligence_api():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health & Context
        h = await client.get("/health")
        assert h.status_code == 200
        me = (await client.get("/api/v1/auth/me")).json()
        assert me["practice"]["bhf_pcns_number"] == "0845129"
        assert len(me["branches"]) == 3
        assert len(me["providers"]) == 6

        # 2. SA Claim Scrubber: Block injury S93.4 without V/W/X/Y external cause
        pats = (await client.get("/api/v1/patients")).json()
        assert len(pats) >= 25
        pat = pats[0]
        prov = me["providers"][0]
        br = me["branches"][0]

        bad_scrub = (await client.post("/api/v1/billing/scrub", json={
            "patient_id": pat["id"], "provider_id": prov["id"], "branch_id": br["id"],
            "account_type": "MEDICAL_AID", "scheme_code": "DISC",
            "lines": [{"tariff_code": "0190", "icd10_primary": "S93.4"}],
        })).json()
        assert bad_scrub["valid"] is False
        assert any(e["code"] == "EXTERNAL_CAUSE_REQUIRED" for e in bad_scrub["errors"])

        # Valid scrub with external cause W19.9 + after-hours modifier 0011
        ok_scrub = (await client.post("/api/v1/billing/scrub", json={
            "patient_id": pat["id"], "provider_id": prov["id"], "branch_id": br["id"],
            "account_type": "MEDICAL_AID", "scheme_code": "DISC",
            "lines": [{"tariff_code": "0190", "icd10_primary": "S93.4", "external_cause_code": "W19.9", "modifiers": ["0011"]}],
        })).json()
        assert ok_scrub["valid"] is True
        assert ok_scrub["total_zar"] > 1000.0
        assert ok_scrub["scheme_portion_zar"] > 0

        # 3. Pluggable EDI Switch MBV
        mbv = (await client.post("/api/v1/switching/mbv", json={
            "scheme_code": "DISC", "membership_number": "DISC400017", "dependant_code": "00",
        })).json()
        assert mbv["eligible_for_claiming"] is True

        # 4. Executive Intelligence, Leakage, Claims, Debtors, Capacity, Inventory, Profitability, AI Auditor
        exec_dash = (await client.get("/api/v1/intelligence/executive")).json()
        assert exec_dash["kpis"]["total_billed_zar"] > 0
        assert len(exec_dash["exposure_breakdown_no_double_count"]) == 4

        leak = (await client.get("/api/v1/intelligence/leakage")).json()
        assert leak["summary"]["open_count"] >= 10
        assert leak["summary"]["POTENTIAL_RECOVERY"] > 0

        claims = (await client.get("/api/v1/intelligence/claims")).json()
        assert claims["total_claims"] > 20
        assert len(claims["by_scheme"]) >= 4

        debtors = (await client.get("/api/v1/intelligence/debtors")).json()
        assert "d180_plus" in debtors["summary_buckets"]

        cap = (await client.get("/api/v1/intelligence/capacity")).json()
        assert len(cap["heatmap"]) == 5

        inv = (await client.get("/api/v1/intelligence/inventory")).json()
        assert inv["kpis"]["expiring_soon_60d_zar"] > 4000
        assert len(inv["procedure_profitability"]) >= 4

        prof = (await client.get("/api/v1/intelligence/profitability")).json()
        assert "profit_vs_cash_gap_zar" in prof["accounting_vs_cashflow"]
        assert len(prof["cash_flow_forecast_90d"]) == 3

        ai = (await client.get("/api/v1/intelligence/ai-auditor?report_type=DAILY")).json()
        assert "ZERO_PHI_EXPOSED" in ai["popia_compliance_badge"]
        assert len(ai["findings"]) >= 4

        # 5. Custom Report Builder + Excel Export
        rep = (await client.post("/api/v1/intelligence/reports/run", json={"dataset": "billing", "dimension": "scheme_code"})).json()
        assert rep["row_count"] >= 3
        xlsx = await client.get("/api/v1/intelligence/reports/export?dataset=billing&dimension=scheme_code&fmt=xlsx")
        assert xlsx.status_code == 200
        assert len(xlsx.content) > 1000

        # 6. Standalone CSV Ingestion + Duplicate Detection
        csv_sample = "inv_no,date,scheme,amount,paid\nEXT-TEST-01,2026-12-01,DISC,1250.00,0.00\nEXT-TEST-01,2026-12-01,DISC,1250.00,0.00"
        imp = (await client.post("/api/v1/intelligence/standalone/import", json={
            "dataset_type": "BILLING", "source_system": "GoodX Export", "filename": "goodx_dec.csv",
            "csv_text": csv_sample,
            "mapping": {"invoice_number": "inv_no", "service_date": "date", "scheme_code": "scheme", "total_zar": "amount", "paid_zar": "paid"},
        })).json()
        assert imp["imported_rows"] == 1
        assert imp["duplicate_rows"] == 1
