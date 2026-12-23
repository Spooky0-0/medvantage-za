from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.sa_utils import validate_sa_id, zar, zar_float
from app.core.security import effective_tenant_id, get_current_user, log_audit
from app.models.domain import (
    Appointment,
    Branch,
    ClinicalAddendum,
    ClinicalEncounter,
    EdiClaim,
    Invoice,
    InvoiceLine,
    Patient,
    PatientMedicalAid,
    Payment,
    Practice,
    Provider,
    User,
)
from app.services.leakage_engine import run_leakage_audit
from app.services.sa_billing_engine import scrub_and_price_claim
from app.services.switch_gateway import get_switch_adapter

router = APIRouter(tags=["Clinical Operations, Diary, SA Billing & EDI Switching"])


class PatientCreate(BaseModel):
    id_type: str = "SA_ID"
    id_number: str
    first_name: str
    last_name: str
    date_of_birth: str | None = None
    gender: str | None = None
    phone_mobile: str = ""
    email: str = ""
    account_type: str = "MEDICAL_AID"
    scheme_code: str | None = None
    scheme_name: str | None = None
    option_name: str | None = None
    membership_number: str | None = None
    dependant_code: str = "00"
    allergies: list[str] = []
    chronic_conditions: list[str] = []


class AppointmentCreate(BaseModel):
    branch_id: str
    provider_id: str
    patient_id: str
    room_name: str = "Room 1"
    appointment_type: str = "STANDARD_CONSULT"
    start_at: str
    duration_minutes: int = 20
    estimated_value_zar: float = 680.0
    reason: str = ""


class AppointmentStatusUpdate(BaseModel):
    status: str


class EncounterCreate(BaseModel):
    patient_id: str
    provider_id: str
    branch_id: str
    specialty_pack_code: str = "gp_primary"
    chief_complaint: str
    subjective: str = ""
    objective: str = ""
    assessment: str = ""
    plan: str = ""
    icd10_codes: list[str] = []
    vitals: dict[str, Any] = {}
    specialty_data: dict[str, Any] = {}
    prescriptions: list[dict[str, Any]] = []


class AddendumCreate(BaseModel):
    provider_id: str
    content: str


class ClaimLineInput(BaseModel):
    line_type: str = "TARIFF"
    tariff_code: str | None = None
    nappi_code: str | None = None
    description: str | None = None
    icd10_primary: str | None = None
    icd10_secondary: str | None = None
    external_cause_code: str | None = None
    modifiers: list[str] = []
    specialty_meta: dict[str, Any] = {}
    quantity: float = 1.0
    unit_price_zar: float | None = None
    use_scheme_rate: bool = False


class InvoiceScrubOrCreate(BaseModel):
    patient_id: str
    provider_id: str
    branch_id: str
    appointment_id: str | None = None
    account_type: str = "MEDICAL_AID"
    scheme_code: str | None = None
    scheme_option: str | None = None
    referring_pcns: str | None = None
    pre_auth_number: str | None = None
    service_date: str | None = None
    lines: list[ClaimLineInput]
    auto_switch_rtcc: bool = False


class PaymentCreate(BaseModel):
    payer_type: str = "PATIENT"
    method: str = "CARD"
    amount_zar: float
    reference: str = ""


class MBVRequest(BaseModel):
    scheme_code: str
    membership_number: str
    dependant_code: str = "00"
    id_number: str = ""


class ResubmitClaimRequest(BaseModel):
    corrected_icd10: str | None = None
    corrected_external_cause: str | None = None
    pre_auth_number: str | None = None
    professional_approval_by: str | None = None


@router.get("/patients")
async def list_patients(q: str | None = Query(default=None), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    pats = (await db.execute(select(Patient).where(Patient.tenant_id == tid).order_by(Patient.created_at.desc()))).scalars().all()
    meds = (await db.execute(select(PatientMedicalAid).where(PatientMedicalAid.tenant_id == tid))).scalars().all()
    med_by_pat = {m.patient_id: m for m in meds}
    out = []
    for p in pats:
        if q and q.lower() not in f"{p.first_name} {p.last_name} {p.id_number} {p.file_number}".lower():
            continue
        m = med_by_pat.get(p.id)
        out.append({
            "id": p.id, "file_number": p.file_number, "id_type": p.id_type, "id_number": p.id_number,
            "first_name": p.first_name, "last_name": p.last_name, "date_of_birth": p.date_of_birth.isoformat(),
            "gender": p.gender, "phone_mobile": p.phone_mobile, "email": p.email, "account_type": p.account_type,
            "allergies": p.allergies, "chronic_conditions": p.chronic_conditions,
            "popia_consent_granted": p.popia_consent_granted,
            "medical_aid": {
                "scheme_code": m.scheme_code, "scheme_name": m.scheme_name, "option_name": m.option_name,
                "membership_number": m.membership_number, "dependant_code": m.dependant_code, "last_mbv_status": m.last_mbv_status,
            } if m else None,
        })
    return out


@router.post("/patients")
async def create_patient(payload: PatientCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    dob = date.fromisoformat(payload.date_of_birth) if payload.date_of_birth else date(1990, 1, 1)
    gender = payload.gender or "F"
    if payload.id_type == "SA_ID":
        info = validate_sa_id(payload.id_number)
        if not info["valid"]:
            raise HTTPException(status_code=400, detail=info["error"])
        if info["date_of_birth"]:
            dob = date.fromisoformat(info["date_of_birth"])
        if info["gender"]:
            gender = info["gender"]

    count = len((await db.execute(select(Patient.id).where(Patient.tenant_id == tid))).all())
    pat = Patient(
        tenant_id=tid, file_number=f"UC-{10001 + count}", id_type=payload.id_type, id_number=payload.id_number.strip(),
        first_name=payload.first_name.strip(), last_name=payload.last_name.strip(), date_of_birth=dob, gender=gender,
        phone_mobile=payload.phone_mobile, email=payload.email, account_type=payload.account_type,
        guarantor_name=f"{payload.first_name} {payload.last_name}", allergies=payload.allergies,
        chronic_conditions=payload.chronic_conditions, popia_consent_granted=True,
    )
    db.add(pat)
    await db.flush()
    if payload.account_type == "MEDICAL_AID" and payload.scheme_code and payload.membership_number:
        db.add(PatientMedicalAid(
            tenant_id=tid, patient_id=pat.id, scheme_code=payload.scheme_code,
            scheme_name=payload.scheme_name or payload.scheme_code, option_name=payload.option_name or "Standard",
            membership_number=payload.membership_number, dependant_code=payload.dependant_code,
            main_member_name=f"{pat.first_name} {pat.last_name}",
        ))
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="PATIENT_CREATED", resource_type="PATIENT", resource_id=pat.id)
    return {"id": pat.id, "file_number": pat.file_number, "date_of_birth": dob.isoformat(), "gender": gender}


@router.get("/appointments")
async def list_appointments(today_only: bool = False, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    appts = (await db.execute(select(Appointment).where(Appointment.tenant_id == tid).order_by(Appointment.start_at.desc()).limit(150))).scalars().all()
    pats = {p.id: p for p in (await db.execute(select(Patient).where(Patient.tenant_id == tid))).scalars().all()}
    provs = {p.id: p for p in (await db.execute(select(Provider).where(Provider.tenant_id == tid))).scalars().all()}
    branches = {b.id: b.name for b in (await db.execute(select(Branch).where(Branch.tenant_id == tid))).scalars().all()}
    today = date.today()
    out = []
    for a in appts:
        if today_only and a.start_at.date() != today:
            continue
        p = pats.get(a.patient_id)
        pr = provs.get(a.provider_id)
        out.append({
            "id": a.id, "branch_id": a.branch_id, "branch_name": branches.get(a.branch_id, ""),
            "provider_id": a.provider_id, "provider_name": f"{pr.title} {pr.full_name}" if pr else "",
            "patient_id": a.patient_id, "patient_name": f"{p.first_name} {p.last_name}" if p else "",
            "room_name": a.room_name, "appointment_type": a.appointment_type, "specialty_pack_code": a.specialty_pack_code,
            "start_at": a.start_at.isoformat(), "duration_minutes": a.duration_minutes,
            "estimated_value_zar": zar_float(a.estimated_value_zar), "status": a.status, "reason": a.reason,
        })
    return out


@router.post("/appointments")
async def create_appointment(payload: AppointmentCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    start_dt = datetime.fromisoformat(payload.start_at.replace("Z", "+00:00"))
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)
    prov = (await db.execute(select(Provider).where(Provider.id == payload.provider_id))).scalar_one_or_none()
    ap = Appointment(
        tenant_id=tid, branch_id=payload.branch_id, provider_id=payload.provider_id, patient_id=payload.patient_id,
        room_name=payload.room_name, appointment_type=payload.appointment_type,
        specialty_pack_code=prov.specialty_pack_code if prov else "gp_primary",
        start_at=start_dt, end_at=start_dt + timedelta(minutes=payload.duration_minutes),
        duration_minutes=payload.duration_minutes, estimated_value_zar=zar(payload.estimated_value_zar),
        status="BOOKED", reason=payload.reason,
    )
    db.add(ap)
    await db.flush()
    return {"id": ap.id, "status": ap.status}


@router.patch("/appointments/{appointment_id}/status")
async def update_appointment_status(appointment_id: str, payload: AppointmentStatusUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    ap = (await db.execute(select(Appointment).where(Appointment.id == appointment_id, Appointment.tenant_id == tid))).scalar_one_or_none()
    if not ap:
        raise HTTPException(status_code=404, detail="Appointment not found")
    ap.status = payload.status.upper()
    return {"id": ap.id, "status": ap.status}


@router.get("/encounters")
async def list_encounters(patient_id: str | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    stmt = select(ClinicalEncounter).where(ClinicalEncounter.tenant_id == tid)
    if patient_id:
        stmt = stmt.where(ClinicalEncounter.patient_id == patient_id)
    encs = (await db.execute(stmt.order_by(ClinicalEncounter.created_at.desc()).limit(50))).scalars().all()
    addenda = (await db.execute(select(ClinicalAddendum).where(ClinicalAddendum.tenant_id == tid))).scalars().all()
    add_by_enc: dict[str, list[dict[str, Any]]] = {}
    for ad in addenda:
        add_by_enc.setdefault(ad.encounter_id, []).append({"id": ad.id, "content": ad.content, "created_at": ad.created_at.isoformat()})
    pats = {p.id: f"{p.first_name} {p.last_name}" for p in (await db.execute(select(Patient).where(Patient.tenant_id == tid))).scalars().all()}
    provs = {p.id: f"{p.title} {p.full_name}" for p in (await db.execute(select(Provider).where(Provider.tenant_id == tid))).scalars().all()}

    return [
        {
            "id": e.id, "patient_id": e.patient_id, "patient_name": pats.get(e.patient_id, ""),
            "provider_id": e.provider_id, "provider_name": provs.get(e.provider_id, ""),
            "specialty_pack_code": e.specialty_pack_code, "encounter_date": e.encounter_date.isoformat(),
            "chief_complaint": e.chief_complaint, "subjective": e.subjective, "objective": e.objective,
            "assessment": e.assessment, "plan": e.plan, "icd10_codes": e.icd10_codes, "vitals": e.vitals,
            "specialty_data": e.specialty_data, "prescriptions": e.prescriptions, "status": e.status,
            "signed_at": e.signed_at.isoformat() if e.signed_at else None, "addenda": add_by_enc.get(e.id, []),
        }
        for e in encs
    ]


@router.post("/encounters")
async def create_encounter(payload: EncounterCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    enc = ClinicalEncounter(
        tenant_id=tid, branch_id=payload.branch_id, patient_id=payload.patient_id, provider_id=payload.provider_id,
        specialty_pack_code=payload.specialty_pack_code, chief_complaint=payload.chief_complaint,
        subjective=payload.subjective, objective=payload.objective, assessment=payload.assessment, plan=payload.plan,
        icd10_codes=payload.icd10_codes, vitals=payload.vitals, specialty_data=payload.specialty_data,
        prescriptions=payload.prescriptions, status="DRAFT",
    )
    db.add(enc)
    await db.flush()
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="CLINICAL_ENCOUNTER_CREATED", resource_type="CLINICAL_ENCOUNTER", resource_id=enc.id)
    return {"id": enc.id, "status": enc.status}


@router.post("/encounters/{encounter_id}/sign")
async def sign_encounter(encounter_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    enc = (await db.execute(select(ClinicalEncounter).where(ClinicalEncounter.id == encounter_id, ClinicalEncounter.tenant_id == tid))).scalar_one_or_none()
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    if enc.status == "SIGNED":
        raise HTTPException(status_code=400, detail="HPCSA Booklet 9: Encounter is already signed and locked. Use an append-only addendum instead.")
    enc.status = "SIGNED"
    enc.signed_at = datetime.now(timezone.utc)
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="CLINICAL_ENCOUNTER_SIGNED_LOCKED", resource_type="CLINICAL_ENCOUNTER", resource_id=enc.id)
    return {"id": enc.id, "status": enc.status, "signed_at": enc.signed_at.isoformat()}


@router.post("/encounters/{encounter_id}/addenda")
async def add_addendum(encounter_id: str, payload: AddendumCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    enc = (await db.execute(select(ClinicalEncounter).where(ClinicalEncounter.id == encounter_id, ClinicalEncounter.tenant_id == tid))).scalar_one_or_none()
    if not enc:
        raise HTTPException(status_code=404, detail="Encounter not found")
    ad = ClinicalAddendum(tenant_id=tid, encounter_id=enc.id, provider_id=payload.provider_id, content=payload.content.strip())
    db.add(ad)
    await db.flush()
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="CLINICAL_ADDENDUM_APPENDED", resource_type="CLINICAL_ENCOUNTER", resource_id=enc.id)
    return {"id": ad.id, "created_at": ad.created_at.isoformat()}


@router.post("/billing/scrub")
async def scrub_claim(payload: InvoiceScrubOrCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    provider = (await db.execute(select(Provider).where(Provider.id == payload.provider_id))).scalar_one_or_none()
    patient = (await db.execute(select(Patient).where(Patient.id == payload.patient_id))).scalar_one_or_none()
    if not (practice and provider and patient):
        raise HTTPException(status_code=404, detail="Practice, provider, or patient not found")
    return await scrub_and_price_claim(
        db, practice=practice, provider=provider, patient=patient,
        account_type=payload.account_type, scheme_code=payload.scheme_code,
        referring_pcns=payload.referring_pcns, pre_auth_number=payload.pre_auth_number,
        lines=[l.model_dump() for l in payload.lines],
    )


@router.get("/billing/invoices")
async def list_invoices(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    invs = (await db.execute(select(Invoice).where(Invoice.tenant_id == tid).order_by(Invoice.service_date.desc()).limit(80))).scalars().all()
    pats = {p.id: f"{p.first_name} {p.last_name}" for p in (await db.execute(select(Patient).where(Patient.tenant_id == tid))).scalars().all()}
    provs = {p.id: f"{p.title} {p.full_name}" for p in (await db.execute(select(Provider).where(Provider.tenant_id == tid))).scalars().all()}
    return [
        {
            "id": i.id, "invoice_number": i.invoice_number, "service_date": i.service_date.isoformat(),
            "patient_id": i.patient_id, "patient_name": pats.get(i.patient_id, ""),
            "provider_id": i.provider_id, "provider_name": provs.get(i.provider_id, ""),
            "account_type": i.account_type, "scheme_code": i.scheme_code, "status": i.status,
            "subtotal_zar": zar_float(i.subtotal_zar), "vat_total_zar": zar_float(i.vat_total_zar),
            "total_zar": zar_float(i.total_zar), "scheme_portion_zar": zar_float(i.scheme_portion_zar),
            "patient_portion_zar": zar_float(i.patient_portion_zar), "scheme_paid_zar": zar_float(i.scheme_paid_zar),
            "patient_paid_zar": zar_float(i.patient_paid_zar),
        }
        for i in invs
    ]


@router.post("/billing/invoices")
async def create_invoice(payload: InvoiceScrubOrCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    provider = (await db.execute(select(Provider).where(Provider.id == payload.provider_id))).scalar_one_or_none()
    patient = (await db.execute(select(Patient).where(Patient.id == payload.patient_id))).scalar_one_or_none()
    if not (practice and provider and patient):
        raise HTTPException(status_code=404, detail="Practice, provider, or patient not found")

    scrub = await scrub_and_price_claim(
        db, practice=practice, provider=provider, patient=patient,
        account_type=payload.account_type, scheme_code=payload.scheme_code,
        referring_pcns=payload.referring_pcns, pre_auth_number=payload.pre_auth_number,
        lines=[l.model_dump() for l in payload.lines],
    )
    if not scrub["valid"]:
        raise HTTPException(status_code=422, detail={"message": "SA Claim Scrubber blocked invoice due to coding errors.", "errors": scrub["errors"]})

    inv_num = f"INV-{date.today().year}-{secrets.token_hex(3).upper()}"
    s_date = date.fromisoformat(payload.service_date) if payload.service_date else date.today()
    inv = Invoice(
        tenant_id=tid, practice_id=practice.id, branch_id=payload.branch_id, patient_id=patient.id,
        provider_id=provider.id, appointment_id=payload.appointment_id, invoice_number=inv_num,
        service_date=s_date, account_type=payload.account_type, scheme_code=payload.scheme_code,
        scheme_option=payload.scheme_option, referring_pcns=payload.referring_pcns,
        pre_auth_number=payload.pre_auth_number, subtotal_zar=zar(scrub["subtotal_zar"]),
        vat_total_zar=zar(scrub["vat_total_zar"]), total_zar=zar(scrub["total_zar"]),
        scheme_portion_zar=zar(scrub["scheme_portion_zar"]), patient_portion_zar=zar(scrub["patient_portion_zar"]),
        status="FINALIZED",
    )
    db.add(inv)
    await db.flush()
    for pl in scrub["lines"]:
        db.add(InvoiceLine(
            tenant_id=tid, invoice_id=inv.id, line_number=pl["line_number"], line_type=pl["line_type"],
            tariff_code=pl["tariff_code"], nappi_code=pl["nappi_code"], description=pl["description"],
            icd10_primary=pl["icd10_primary"], icd10_secondary=pl["icd10_secondary"],
            external_cause_code=pl["external_cause_code"], is_pmb=pl["is_pmb"], modifiers=pl["modifiers"],
            specialty_meta=pl["specialty_meta"], quantity=Decimal(str(pl["quantity"])),
            unit_price_zar=zar(pl["unit_price_zar"]), expected_scheme_rate_zar=zar(pl["expected_scheme_rate_zar"]),
            vat_zar=zar(pl["vat_zar"]), line_total_zar=zar(pl["line_total_zar"]),
            scheme_amount_zar=zar(pl["scheme_amount_zar"]), patient_copay_zar=zar(pl["patient_copay_zar"]),
        ))
    await db.flush()

    rtcc_result = None
    if payload.auto_switch_rtcc and payload.account_type == "MEDICAL_AID" and payload.scheme_code:
        rtcc_result = await _switch_invoice_rtcc(db, tid, inv, practice, scrub["lines"])

    await run_leakage_audit(db, tid)
    return {"invoice_id": inv.id, "invoice_number": inv.invoice_number, "scrub": scrub, "rtcc": rtcc_result}


async def _switch_invoice_rtcc(db: AsyncSession, tid: str, inv: Invoice, practice: Practice, lines_dicts: list[dict[str, Any]]) -> dict[str, Any]:
    med = (await db.execute(select(PatientMedicalAid).where(PatientMedicalAid.patient_id == inv.patient_id))).scalars().first()
    adapter = get_switch_adapter(practice.default_switch_provider)
    resp = await adapter.submit_realtime_claim(
        practice_pcns=practice.bhf_pcns_number,
        scheme_code=inv.scheme_code or (med.scheme_code if med else "DISC"),
        membership_number=med.membership_number if med else "DISC400001",
        dependant_code=med.dependant_code if med else "00",
        total_zar=inv.total_zar,
        scheme_portion_zar=inv.scheme_portion_zar,
        lines=lines_dicts,
        pre_auth_number=inv.pre_auth_number,
    )
    cl = EdiClaim(
        tenant_id=tid, invoice_id=inv.id, switch_provider=adapter.provider_name, claim_mode="RTCC",
        switch_reference=resp["switch_reference"], scheme_code=inv.scheme_code or "DISC",
        scheme_option=inv.scheme_option or "", submitted_amount_zar=inv.scheme_portion_zar,
        approved_amount_zar=zar(resp["approved_amount_zar"]), paid_amount_zar=Decimal("0.00"),
        patient_liability_zar=zar(resp["patient_liability_zar"]), status=resp["status"],
        rejection_code=resp["rejection_code"], rejection_reason=resp["rejection_reason"],
        service_date=inv.service_date, submission_deadline=inv.service_date + timedelta(days=120),
        response_payload=resp,
    )
    db.add(cl)
    inv.status = "REJECTED" if resp["status"] == "REJECTED" else "SWITCHED"
    await db.flush()
    return {**resp, "claim_id": cl.id}


@router.post("/switching/mbv")
async def verify_member_benefits(payload: MBVRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    adapter = get_switch_adapter(practice.default_switch_provider if practice else "SIMULATOR")
    return await adapter.verify_benefits(
        scheme_code=payload.scheme_code, membership_number=payload.membership_number,
        dependant_code=payload.dependant_code, id_number=payload.id_number,
    )


@router.post("/switching/rtcc/{invoice_id}")
async def submit_invoice_rtcc(invoice_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    inv = (await db.execute(select(Invoice).where(Invoice.id == invoice_id, Invoice.tenant_id == tid))).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    lines = (await db.execute(select(InvoiceLine).where(InvoiceLine.invoice_id == inv.id))).scalars().all()
    lines_dicts = [{"tariff_code": l.tariff_code, "icd10_primary": l.icd10_primary, "external_cause_code": l.external_cause_code, "is_pmb": l.is_pmb} for l in lines]
    res = await _switch_invoice_rtcc(db, tid, inv, practice, lines_dicts)
    await run_leakage_audit(db, tid)
    return res


@router.post("/switching/claims/{claim_id}/resubmit")
async def resubmit_claim(claim_id: str, payload: ResubmitClaimRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    cl = (await db.execute(select(EdiClaim).where(EdiClaim.id == claim_id, EdiClaim.tenant_id == tid))).scalar_one_or_none()
    if not cl:
        raise HTTPException(status_code=404, detail="Claim not found")
    if (payload.corrected_icd10 or payload.corrected_external_cause) and not payload.professional_approval_by:
        raise HTTPException(status_code=400, detail="HPCSA Governance: Clinical or ICD-10-ZA code changes require authorised professional approval.")
    inv = (await db.execute(select(Invoice).where(Invoice.id == cl.invoice_id))).scalar_one_or_none()
    if inv and payload.pre_auth_number:
        inv.pre_auth_number = payload.pre_auth_number
        cl.pre_auth_number = payload.pre_auth_number
    cl.resubmission_count += 1
    cl.status = "ACCEPTED"
    cl.rejection_code = None
    cl.rejection_reason = None
    cl.approved_amount_zar = cl.submitted_amount_zar
    if inv:
        inv.status = "SWITCHED"
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="EDI_CLAIM_RESUBMITTED", resource_type="EDI_CLAIM", resource_id=cl.id, metadata=payload.model_dump())
    return {"claim_id": cl.id, "status": cl.status, "resubmission_count": cl.resubmission_count, "approved_amount_zar": zar_float(cl.approved_amount_zar)}


@router.post("/billing/invoices/{invoice_id}/payments")
async def record_payment(invoice_id: str, payload: PaymentCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    inv = (await db.execute(select(Invoice).where(Invoice.id == invoice_id, Invoice.tenant_id == tid))).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    amt = zar(payload.amount_zar)
    pay = Payment(
        tenant_id=tid, invoice_id=inv.id, patient_id=inv.patient_id, payer_type=payload.payer_type,
        method=payload.method, amount_zar=amt, reference=payload.reference or f"PAY-{inv.invoice_number}",
        is_allocated=True, bank_reconciled=True,
    )
    db.add(pay)
    if payload.payer_type == "MEDICAL_AID":
        inv.scheme_paid_zar = zar(inv.scheme_paid_zar + amt)
    else:
        inv.patient_paid_zar = zar(inv.patient_paid_zar + amt)
    if (inv.scheme_paid_zar + inv.patient_paid_zar) >= inv.total_zar:
        inv.status = "PAID"
    else:
        inv.status = "PARTIAL"
    await db.flush()
    return {"payment_id": pay.id, "invoice_status": inv.status}
