from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.sa_utils import zar, zar_float
from app.core.security import effective_tenant_id, get_current_user, log_audit
from app.models.domain import BankTransaction, DebtorFollowup, Invoice, LeakageException, SavedReport, StandaloneImportJob, User
from app.services.intelligence_service import (
    export_rows_to_csv,
    export_rows_to_xlsx,
    generate_ai_practice_auditor,
    get_capacity_intelligence,
    get_claims_intelligence,
    get_debtors_intelligence,
    get_executive_dashboard,
    get_inventory_costing_intelligence,
    get_profitability_intelligence,
    process_standalone_csv_import,
    run_custom_report,
)
from app.services.leakage_engine import run_leakage_audit

router = APIRouter(prefix="/intelligence", tags=["Practice Intelligence & Revenue Optimisation"])


class LeakageUpdate(BaseModel):
    status: str | None = None
    assigned_to: str | None = None
    verified_recovery_zar: float | None = None
    note: str | None = None


class FollowupCreate(BaseModel):
    invoice_id: str
    action_type: str = "REMINDER"  # REMINDER | PAYMENT_LINK | ARRANGEMENT | PHONE_CALL | HANDOVER
    channel: str = "WHATSAPP"
    assigned_staff: str = "Collections Desk"
    arrangement_monthly_zar: float | None = None
    notes: str = ""


class CustomReportRequest(BaseModel):
    name: str | None = None
    dataset: str = "billing"
    dimension: str = "scheme_code"
    metrics: list[str] = ["total_zar", "collected_zar", "count"]
    chart_type: str = "BAR"
    date_from: str | None = None
    date_to: str | None = None
    save_template: bool = False


class StandaloneImportRequest(BaseModel):
    dataset_type: str = "BILLING"
    source_system: str = "GoodX / External PMS"
    filename: str = "export.csv"
    csv_text: str
    mapping: dict[str, str] = {}


@router.get("/executive")
async def executive_dashboard(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    granularity: str = Query(default="month"),
    branch_ids: list[str] | None = Query(default=None),
    provider_ids: list[str] | None = Query(default=None),
    scheme_codes: list[str] | None = Query(default=None),
    tariff_codes: list[str] | None = Query(default=None),
    appointment_types: list[str] | None = Query(default=None),
    revenue_categories: list[str] | None = Query(default=None),
    payment_methods: list[str] | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    return await get_executive_dashboard(
        db, tid,
        date_from=date_from, date_to=date_to, granularity=granularity,
        branch_ids=branch_ids, provider_ids=provider_ids, scheme_codes=scheme_codes,
        tariff_codes=tariff_codes, appointment_types=appointment_types,
        revenue_categories=revenue_categories, payment_methods=payment_methods,
    )


@router.get("/leakage")
async def list_leakage_exceptions(
    bucket: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    rows = (await db.execute(select(LeakageException).where(LeakageException.tenant_id == tid).order_by(LeakageException.financial_value_zar.desc()))).scalars().all()
    summary = {
        "CONFIRMED_LOSS": 0.0,
        "OUTSTANDING_RECEIVABLE": 0.0,
        "POTENTIAL_RECOVERY": 0.0,
        "VERIFIED_RECOVERED": 0.0,
        "open_count": 0,
    }
    filtered = []
    for e in rows:
        summary["VERIFIED_RECOVERED"] = round(summary["VERIFIED_RECOVERED"] + zar_float(e.verified_recovery_zar), 2)
        if e.status in {"OPEN", "IN_PROGRESS", "PENDING_APPROVAL"}:
            summary["open_count"] += 1
            if e.exposure_bucket in summary:
                summary[e.exposure_bucket] = round(summary[e.exposure_bucket] + zar_float(e.financial_value_zar), 2)
        if bucket and e.exposure_bucket != bucket:
            continue
        if status and e.status != status:
            continue
        if priority and e.priority != priority:
            continue
        filtered.append({
            "id": e.id, "ref_number": e.ref_number, "rule_code": e.rule_code,
            "exposure_bucket": e.exposure_bucket, "title": e.title, "reason": e.reason,
            "financial_value_zar": zar_float(e.financial_value_zar),
            "verified_recovery_zar": zar_float(e.verified_recovery_zar),
            "priority": e.priority, "status": e.status, "assigned_to": e.assigned_to,
            "recommended_action": e.recommended_action,
            "requires_clinical_approval": e.requires_clinical_approval,
            "resolution_deadline": e.resolution_deadline.isoformat(),
            "scheme_code": e.scheme_code, "supporting_records": e.supporting_records,
            "audit_history": e.audit_history, "detected_at": e.detected_at.isoformat(),
        })
    return {"summary": summary, "exceptions": filtered}


@router.post("/leakage/scan")
async def trigger_leakage_scan(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    res = await run_leakage_audit(db, tid)
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="LEAKAGE_AUDIT_SCAN_EXECUTED", resource_type="LEAKAGE_ENGINE", metadata=res)
    return res


@router.patch("/leakage/{exception_id}")
async def update_leakage_exception(exception_id: str, payload: LeakageUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    ex = (await db.execute(select(LeakageException).where(LeakageException.id == exception_id, LeakageException.tenant_id == tid))).scalar_one_or_none()
    if not ex:
        raise HTTPException(status_code=404, detail="Leakage exception not found")
    changes = []
    if payload.status:
        ex.status = payload.status.upper()
        changes.append(f"Status -> {ex.status}")
    if payload.assigned_to is not None:
        ex.assigned_to = payload.assigned_to
        changes.append(f"Assigned -> {ex.assigned_to}")
    if payload.verified_recovery_zar is not None:
        ex.verified_recovery_zar = zar(payload.verified_recovery_zar)
        changes.append(f"Verified recovery -> R{ex.verified_recovery_zar:.2f}")
    hist = list(ex.audit_history or [])
    hist.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "actor": user.full_name,
        "action": "UPDATED",
        "note": payload.note or "; ".join(changes) or "Reviewed",
    })
    ex.audit_history = hist
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="LEAKAGE_EXCEPTION_UPDATED", resource_type="LEAKAGE_EXCEPTION", resource_id=ex.id, metadata={"changes": changes})
    return {"id": ex.id, "ref_number": ex.ref_number, "status": ex.status, "verified_recovery_zar": zar_float(ex.verified_recovery_zar)}


@router.get("/claims")
async def claims_intelligence(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await get_claims_intelligence(db, effective_tenant_id(user))


@router.get("/debtors")
async def debtors_intelligence(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await get_debtors_intelligence(db, effective_tenant_id(user))


@router.post("/debtors/followups")
async def create_debtor_followup(payload: FollowupCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    inv = (await db.execute(select(Invoice).where(Invoice.id == payload.invoice_id, Invoice.tenant_id == tid))).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    link = f"https://pay.medvantage.co.za/za/{inv.invoice_number}" if payload.action_type in {"PAYMENT_LINK", "REMINDER", "ARRANGEMENT"} else None
    fu = DebtorFollowup(
        tenant_id=tid, invoice_id=inv.id, patient_id=inv.patient_id,
        assigned_staff=payload.assigned_staff, action_type=payload.action_type, channel=payload.channel,
        status="PROMISE_TO_PAY" if payload.action_type == "ARRANGEMENT" else "SENT",
        arrangement_monthly_zar=zar(payload.arrangement_monthly_zar) if payload.arrangement_monthly_zar else None,
        payment_link_url=link, notes=payload.notes,
    )
    db.add(fu)
    await db.flush()
    return {"id": fu.id, "status": fu.status, "payment_link_url": link}


@router.post("/debtors/bank/{txn_id}/reconcile")
async def reconcile_bank_txn(txn_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    bt = (await db.execute(select(BankTransaction).where(BankTransaction.id == txn_id, BankTransaction.tenant_id == tid))).scalar_one_or_none()
    if not bt:
        raise HTTPException(status_code=404, detail="Bank transaction not found")
    bt.reconciliation_status = "MATCHED"
    await db.flush()
    return {"id": bt.id, "status": bt.reconciliation_status}


@router.get("/capacity")
async def capacity_intelligence(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await get_capacity_intelligence(db, effective_tenant_id(user))


@router.get("/inventory")
async def inventory_intelligence(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await get_inventory_costing_intelligence(db, effective_tenant_id(user))


@router.get("/profitability")
async def profitability_intelligence(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await get_profitability_intelligence(db, effective_tenant_id(user))


@router.get("/ai-auditor")
async def ai_practice_auditor(report_type: str = Query(default="DAILY"), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await generate_ai_practice_auditor(db, effective_tenant_id(user), report_type=report_type.upper())


@router.post("/reports/run")
async def execute_custom_report(payload: CustomReportRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    result = await run_custom_report(db, tid, payload.model_dump())
    if payload.save_template and payload.name:
        sr = SavedReport(tenant_id=tid, name=payload.name, description=f"{payload.dataset} grouped by {payload.dimension}", config=payload.model_dump(), created_by=user.full_name)
        db.add(sr)
        await db.flush()
        result["saved_template_id"] = sr.id
    return result


@router.get("/reports/saved")
async def list_saved_reports(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    rows = (await db.execute(select(SavedReport).where(SavedReport.tenant_id == tid).order_by(SavedReport.created_at.desc()))).scalars().all()
    return [{"id": r.id, "name": r.name, "description": r.description, "config": r.config, "created_by": r.created_by} for r in rows]


@router.get("/reports/export")
async def export_custom_report(
    dataset: str = Query(default="billing"),
    dimension: str = Query(default="scheme_code"),
    fmt: str = Query(default="xlsx"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    tid = effective_tenant_id(user)
    data = await run_custom_report(db, tid, {"dataset": dataset, "dimension": dimension})
    rows = data["rows"]
    if fmt.lower() == "csv":
        content = export_rows_to_csv(rows)
        return Response(content=content, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="medvantage_{dataset}_{dimension}.csv"'})
    content = export_rows_to_xlsx(rows, sheet_title=f"{dataset}_{dimension}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="medvantage_{dataset}_{dimension}.xlsx"'},
    )


@router.post("/standalone/import")
async def import_standalone_csv(payload: StandaloneImportRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    return await process_standalone_csv_import(
        db,
        tenant_id=tid,
        dataset_type=payload.dataset_type.upper(),
        source_system=payload.source_system,
        filename=payload.filename,
        csv_text=payload.csv_text,
        mapping=payload.mapping,
    )


@router.get("/standalone/jobs")
async def list_standalone_jobs(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    rows = (await db.execute(select(StandaloneImportJob).where(StandaloneImportJob.tenant_id == tid).order_by(StandaloneImportJob.created_at.desc()).limit(20))).scalars().all()
    return [
        {
            "id": j.id, "dataset_type": j.dataset_type, "source_system": j.source_system,
            "filename": j.filename, "total_rows": j.total_rows, "imported_rows": j.imported_rows,
            "duplicate_rows": j.duplicate_rows, "error_rows": j.error_rows,
            "reconciliation_summary": j.reconciliation_summary, "status": j.status,
            "created_at": j.created_at.isoformat(),
        }
        for j in rows
    ]
