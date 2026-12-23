from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sa_utils import zar, zar_float
from app.models.domain import (
    Appointment,
    BankTransaction,
    EdiClaim,
    Invoice,
    InvoiceLine,
    LeakageException,
    Patient,
    Payment,
    Provider,
)


RULE_CATALOG: dict[str, dict[str, str]] = {
    "UNBILLED_CONSULTATION": {
        "title": "Completed consultation without invoice",
        "bucket": "POTENTIAL_RECOVERY",
        "priority": "CRITICAL",
    },
    "INVOICED_NOT_SWITCHED": {
        "title": "Medical aid invoice not submitted to switch",
        "bucket": "POTENTIAL_RECOVERY",
        "priority": "HIGH",
    },
    "REJECTED_CLAIM": {
        "title": "Rejected medical aid claim awaiting resubmission",
        "bucket": "POTENTIAL_RECOVERY",
        "priority": "CRITICAL",
    },
    "PARTIALLY_PAID_CLAIM": {
        "title": "Partially paid claim with unresolved shortfall",
        "bucket": "OUTSTANDING_RECEIVABLE",
        "priority": "HIGH",
    },
    "POTENTIAL_SCHEME_UNDERPAYMENT": {
        "title": "Medical aid paid below expected scheme tariff",
        "bucket": "POTENTIAL_RECOVERY",
        "priority": "HIGH",
    },
    "UNALLOCATED_PAYMENT": {
        "title": "Unallocated receipt / bank credit requiring matching",
        "bucket": "OUTSTANDING_RECEIVABLE",
        "priority": "MEDIUM",
    },
    "OUTSTANDING_PATIENT_COPAY": {
        "title": "Overdue patient co-payment balance (>30 days)",
        "bucket": "OUTSTANDING_RECEIVABLE",
        "priority": "MEDIUM",
    },
    "INCOMPLETE_BILLING_INFO": {
        "title": "Incomplete SA coding / ICD-10-ZA / external cause metadata",
        "bucket": "POTENTIAL_RECOVERY",
        "priority": "HIGH",
    },
    "DEADLINE_APPROACHING": {
        "title": "Claim approaching SA 120-day medical scheme submission deadline",
        "bucket": "POTENTIAL_RECOVERY",
        "priority": "CRITICAL",
    },
    "REMITTANCE_BANK_DISCREPANCY": {
        "title": "Discrepancy between invoice, remittance and bank receipt",
        "bucket": "OUTSTANDING_RECEIVABLE",
        "priority": "HIGH",
    },
    "EXCESSIVE_WRITEOFF_DISCOUNT": {
        "title": "Excessive credit note, write-off or unauthorised discount",
        "bucket": "CONFIRMED_LOSS",
        "priority": "HIGH",
    },
    "DUPLICATE_BILLING_ENTRY": {
        "title": "Potentially duplicated billing entry detected",
        "bucket": "CONFIRMED_LOSS",
        "priority": "MEDIUM",
    },
}


async def run_leakage_audit(db: AsyncSession, tenant_id: str) -> dict[str, Any]:
    """
    Executes all 12 deterministic South African Revenue Leakage Detection rules.
    Uses idempotent fingerprints to prevent duplicate exceptions and strictly separates:
      - CONFIRMED_LOSS
      - OUTSTANDING_RECEIVABLE
      - POTENTIAL_RECOVERY
      - ESTIMATED_MISSED_REVENUE
    so financial totals are never double-counted.
    """
    today = date.today()
    now_iso = datetime.now(timezone.utc).isoformat()

    existing_res = await db.execute(select(LeakageException).where(LeakageException.tenant_id == tenant_id))
    existing_by_fp = {e.fingerprint: e for e in existing_res.scalars().all()}
    next_seq = len(existing_by_fp) + 1

    appts = (await db.execute(select(Appointment).where(Appointment.tenant_id == tenant_id))).scalars().all()
    invoices = (await db.execute(select(Invoice).where(Invoice.tenant_id == tenant_id))).scalars().all()
    lines = (await db.execute(select(InvoiceLine).where(InvoiceLine.tenant_id == tenant_id))).scalars().all()
    claims = (await db.execute(select(EdiClaim).where(EdiClaim.tenant_id == tenant_id))).scalars().all()
    payments = (await db.execute(select(Payment).where(Payment.tenant_id == tenant_id))).scalars().all()
    bank_txns = (await db.execute(select(BankTransaction).where(BankTransaction.tenant_id == tenant_id))).scalars().all()
    patients = {p.id: p for p in (await db.execute(select(Patient).where(Patient.tenant_id == tenant_id))).scalars().all()}
    providers = {p.id: p for p in (await db.execute(select(Provider).where(Provider.tenant_id == tenant_id))).scalars().all()}

    invoiced_appt_ids = {inv.appointment_id for inv in invoices if inv.appointment_id}
    claims_by_inv: dict[str, list[EdiClaim]] = defaultdict(list)
    for cl in claims:
        claims_by_inv[cl.invoice_id].append(cl)
    lines_by_inv: dict[str, list[InvoiceLine]] = defaultdict(list)
    for ln in lines:
        lines_by_inv[ln.invoice_id].append(ln)

    candidates: list[dict[str, Any]] = []

    # RULE 1: Completed consultations without corresponding invoices
    for ap in appts:
        if ap.status in {"COMPLETED", "DEPARTED"} and ap.id not in invoiced_appt_ids:
            pat = patients.get(ap.patient_id)
            prov = providers.get(ap.provider_id)
            candidates.append({
                "fingerprint": f"R1:{ap.id}",
                "rule_code": "UNBILLED_CONSULTATION",
                "exposure_bucket": "POTENTIAL_RECOVERY",
                "title": f"Unbilled consultation — {pat.first_name + ' ' + pat.last_name if pat else 'Patient'}",
                "reason": f"Appointment on {ap.start_at.date().isoformat()} ({ap.appointment_type}) with {prov.full_name if prov else 'Provider'} was completed but has no invoice.",
                "financial_value_zar": zar(ap.estimated_value_zar),
                "priority": "CRITICAL",
                "assigned_to": "Billing Desk",
                "recommended_action": "Generate SARS tax invoice from encounter notes, scrub ICD-10-ZA codes, and submit via EDI switch.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=3),
                "branch_id": ap.branch_id,
                "provider_id": ap.provider_id,
                "scheme_code": None,
                "supporting_records": {"appointment_id": ap.id, "patient_id": ap.patient_id, "service_date": ap.start_at.date().isoformat()},
            })

    # Track invoice IDs already counted in higher-priority claim buckets to avoid double-counting!
    accounted_scheme_invoices: set[str] = set()

    # RULE 9: Claims approaching 120-day SA scheme submission deadline (or already expired -> CONFIRMED_LOSS)
    for inv in invoices:
        if inv.account_type == "MEDICAL_AID" and inv.scheme_portion_zar > inv.scheme_paid_zar:
            deadline = inv.service_date + timedelta(days=120)
            days_left = (deadline - today).days
            inv_claims = claims_by_inv.get(inv.id, [])
            has_rejected_or_unsubmitted = (not inv_claims) or any(c.status in {"REJECTED", "PENDING"} for c in inv_claims)
            if has_rejected_or_unsubmitted and days_left <= 25:
                outstanding = zar(inv.scheme_portion_zar - inv.scheme_paid_zar)
                expired = days_left < 0
                accounted_scheme_invoices.add(inv.id)
                candidates.append({
                    "fingerprint": f"R9:{inv.id}",
                    "rule_code": "DEADLINE_APPROACHING",
                    "exposure_bucket": "CONFIRMED_LOSS" if expired else "POTENTIAL_RECOVERY",
                    "title": f"{'Expired' if expired else 'Urgent 120-day deadline'} — {inv.invoice_number}",
                    "reason": (
                        f"Invoice {inv.invoice_number} ({inv.scheme_code}) exceeded the 120-day SA medical scheme cutoff ({abs(days_left)}d overdue)."
                        if expired
                        else f"Invoice {inv.invoice_number} ({inv.scheme_code}) has only {days_left} days left before the 120-day statutory medical aid submission cutoff."
                    ),
                    "financial_value_zar": outstanding,
                    "priority": "CRITICAL",
                    "assigned_to": "Senior Claims Specialist",
                    "recommended_action": "Immediately correct rejection/missing fields and switch before stale-claim expiry." if not expired else "Log stale-claim write-off or submit formal late-claim motivation to scheme.",
                    "requires_clinical_approval": False,
                    "resolution_deadline": deadline if not expired else today + timedelta(days=2),
                    "branch_id": inv.branch_id,
                    "provider_id": inv.provider_id,
                    "scheme_code": inv.scheme_code,
                    "supporting_records": {"invoice_id": inv.id, "invoice_number": inv.invoice_number, "days_left": days_left},
                })

    # RULE 2: Invoiced medical aid services without claim submissions
    for inv in invoices:
        if inv.id in accounted_scheme_invoices:
            continue
        if inv.account_type == "MEDICAL_AID" and inv.status in {"FINALIZED", "DRAFT"} and inv.scheme_portion_zar > 0 and not claims_by_inv.get(inv.id):
            accounted_scheme_invoices.add(inv.id)
            candidates.append({
                "fingerprint": f"R2:{inv.id}",
                "rule_code": "INVOICED_NOT_SWITCHED",
                "exposure_bucket": "POTENTIAL_RECOVERY",
                "title": f"Unsubmitted medical aid invoice — {inv.invoice_number}",
                "reason": f"Invoice {inv.invoice_number} for {inv.scheme_code} (R{inv.scheme_portion_zar:.2f}) has not been switched via EDI.",
                "financial_value_zar": zar(inv.scheme_portion_zar),
                "priority": "HIGH",
                "assigned_to": "Claims Administrator",
                "recommended_action": "Run SA Claim Scrubber and submit RTCC claim through active EDI switch.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=5),
                "branch_id": inv.branch_id,
                "provider_id": inv.provider_id,
                "scheme_code": inv.scheme_code,
                "supporting_records": {"invoice_id": inv.id, "invoice_number": inv.invoice_number},
            })

    # RULE 3, 4, 5: Rejected, Partially Paid & Underpaid Medical Aid Claims
    for cl in claims:
        inv = next((i for i in invoices if i.id == cl.invoice_id), None)
        if not inv:
            continue
        if cl.status == "REJECTED" and inv.id not in accounted_scheme_invoices:
            accounted_scheme_invoices.add(inv.id)
            needs_clin = cl.rejection_code in {"21", "22"}
            candidates.append({
                "fingerprint": f"R3:{cl.id}",
                "rule_code": "REJECTED_CLAIM",
                "exposure_bucket": "POTENTIAL_RECOVERY",
                "title": f"Rejected claim [{cl.rejection_code or 'ERR'}] — {inv.invoice_number}",
                "reason": f"{cl.scheme_code} rejected claim {cl.switch_reference}: {cl.rejection_reason or 'Scheme rejection'}.",
                "financial_value_zar": zar(cl.submitted_amount_zar),
                "priority": "CRITICAL" if cl.is_pmb_exception else "HIGH",
                "assigned_to": "Claims Specialist",
                "recommended_action": (
                    "Request authorised practitioner approval to correct ICD-10-ZA / external cause code, then resubmit."
                    if needs_clin
                    else "Verify dependant/pre-auth/PMB motivation and resubmit claim via EDI switch."
                ),
                "requires_clinical_approval": needs_clin,
                "resolution_deadline": min(cl.submission_deadline, today + timedelta(days=7)),
                "branch_id": inv.branch_id,
                "provider_id": inv.provider_id,
                "scheme_code": cl.scheme_code,
                "supporting_records": {"claim_id": cl.id, "invoice_id": inv.id, "switch_reference": cl.switch_reference, "rejection_code": cl.rejection_code},
            })
        elif cl.status == "PARTIAL" and cl.submitted_amount_zar > cl.paid_amount_zar and inv.id not in accounted_scheme_invoices:
            shortfall = zar(cl.submitted_amount_zar - cl.paid_amount_zar)
            inv_lines = lines_by_inv.get(inv.id, [])
            expected_scheme = zar(sum((l.scheme_amount_zar for l in inv_lines), Decimal("0.00")))
            if expected_scheme > cl.paid_amount_zar + Decimal("20.00"):
                # RULE 5: Potential medical aid underpayment below expected scheme rate
                underpaid = zar(expected_scheme - cl.paid_amount_zar)
                accounted_scheme_invoices.add(inv.id)
                candidates.append({
                    "fingerprint": f"R5:{cl.id}",
                    "rule_code": "POTENTIAL_SCHEME_UNDERPAYMENT",
                    "exposure_bucket": "POTENTIAL_RECOVERY",
                    "title": f"Scheme underpayment vs tariff — {inv.invoice_number}",
                    "reason": f"{cl.scheme_code} paid R{cl.paid_amount_zar:.2f} against expected scheme tariff R{expected_scheme:.2f} (R{underpaid:.2f} underpayment).",
                    "financial_value_zar": underpaid,
                    "priority": "HIGH",
                    "assigned_to": "RCM Auditor",
                    "recommended_action": "Audit eRA line remittance against contracted scheme/DSP tariff and lodge scheme short-pay query.",
                    "requires_clinical_approval": False,
                    "resolution_deadline": today + timedelta(days=14),
                    "branch_id": inv.branch_id,
                    "provider_id": inv.provider_id,
                    "scheme_code": cl.scheme_code,
                    "supporting_records": {"claim_id": cl.id, "invoice_id": inv.id, "expected_zar": zar_float(expected_scheme), "paid_zar": zar_float(cl.paid_amount_zar)},
                })
            elif shortfall > Decimal("0.00"):
                # RULE 4: Partially paid claim shortfall
                accounted_scheme_invoices.add(inv.id)
                candidates.append({
                    "fingerprint": f"R4:{cl.id}",
                    "rule_code": "PARTIALLY_PAID_CLAIM",
                    "exposure_bucket": "OUTSTANDING_RECEIVABLE",
                    "title": f"Partially paid claim shortfall — {inv.invoice_number}",
                    "reason": f"{cl.scheme_code} settled R{cl.paid_amount_zar:.2f} of R{cl.submitted_amount_zar:.2f}; balance R{shortfall:.2f} requires allocation/patient billing.",
                    "financial_value_zar": shortfall,
                    "priority": "MEDIUM",
                    "assigned_to": "Accounts Receivable",
                    "recommended_action": "Confirm patient co-payment liability and dispatch statement with PayFast/Yoco payment link.",
                    "requires_clinical_approval": False,
                    "resolution_deadline": today + timedelta(days=10),
                    "branch_id": inv.branch_id,
                    "provider_id": inv.provider_id,
                    "scheme_code": cl.scheme_code,
                    "supporting_records": {"claim_id": cl.id, "invoice_id": inv.id, "shortfall_zar": zar_float(shortfall)},
                })

    # RULE 6: Unallocated payments
    for pay in payments:
        if not pay.is_allocated:
            candidates.append({
                "fingerprint": f"R6:{pay.id}",
                "rule_code": "UNALLOCATED_PAYMENT",
                "exposure_bucket": "OUTSTANDING_RECEIVABLE",
                "title": f"Unallocated receipt ({pay.reference or pay.method})",
                "reason": f"Receipt of R{pay.amount_zar:.2f} via {pay.method} on {pay.received_at.date().isoformat()} is not allocated to any invoice.",
                "financial_value_zar": zar(pay.amount_zar),
                "priority": "MEDIUM",
                "assigned_to": "Bookkeeper",
                "recommended_action": "Match EFT/eRA payment reference against open debtor ledger to prevent overstated age analysis.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=5),
                "branch_id": None,
                "provider_id": None,
                "scheme_code": None,
                "supporting_records": {"payment_id": pay.id, "reference": pay.reference},
            })

    # RULE 7: Outstanding patient co-payments > 30 days
    for inv in invoices:
        pat_due = zar(inv.patient_portion_zar - inv.patient_paid_zar)
        age_days = (today - inv.service_date).days
        if pat_due > Decimal("50.00") and age_days > 30 and inv.status != "WRITTEN_OFF":
            pat = patients.get(inv.patient_id)
            candidates.append({
                "fingerprint": f"R7:{inv.id}",
                "rule_code": "OUTSTANDING_PATIENT_COPAY",
                "exposure_bucket": "OUTSTANDING_RECEIVABLE",
                "title": f"Overdue patient co-payment ({age_days}d) — {pat.first_name + ' ' + pat.last_name if pat else inv.invoice_number}",
                "reason": f"Patient portion of R{pat_due:.2f} on {inv.invoice_number} is {age_days} days overdue.",
                "financial_value_zar": pat_due,
                "priority": "HIGH" if age_days >= 90 else "MEDIUM",
                "assigned_to": "Collections Desk",
                "recommended_action": "Send authorised WhatsApp/SMS reminder with secure payment link or set up monthly payment arrangement.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=7),
                "branch_id": inv.branch_id,
                "provider_id": inv.provider_id,
                "scheme_code": inv.scheme_code,
                "supporting_records": {"invoice_id": inv.id, "patient_id": inv.patient_id, "age_days": age_days},
            })

    # RULE 8: Incomplete billing metadata (missing ICD-10 or S/T without V/W/X/Y)
    for inv in invoices:
        if inv.id in accounted_scheme_invoices:
            continue
        inv_lines = lines_by_inv.get(inv.id, [])
        bad_lines = [
            l for l in inv_lines
            if (not l.icd10_primary)
            or (l.icd10_primary.startswith(("S", "T")) and not (l.external_cause_code or "").startswith(("V", "W", "X", "Y")))
        ]
        if bad_lines and inv.status in {"DRAFT", "FINALIZED"}:
            candidates.append({
                "fingerprint": f"R8:{inv.id}",
                "rule_code": "INCOMPLETE_BILLING_INFO",
                "exposure_bucket": "POTENTIAL_RECOVERY",
                "title": f"Incomplete SA coding metadata — {inv.invoice_number}",
                "reason": f"{len(bad_lines)} line(s) on {inv.invoice_number} are missing required ICD-10-ZA or V/W/X/Y external cause codes.",
                "financial_value_zar": zar(inv.total_zar),
                "priority": "HIGH",
                "assigned_to": "Coding Reviewer",
                "recommended_action": "Obtain clinician sign-off on missing ICD-10-ZA / external cause codes prior to EDI submission.",
                "requires_clinical_approval": True,
                "resolution_deadline": today + timedelta(days=4),
                "branch_id": inv.branch_id,
                "provider_id": inv.provider_id,
                "scheme_code": inv.scheme_code,
                "supporting_records": {"invoice_id": inv.id, "line_count": len(bad_lines)},
            })

    # RULE 10: Discrepancies between remittances and bank receipts
    for bt in bank_txns:
        if bt.reconciliation_status in {"DISCREPANCY", "UNALLOCATED"}:
            candidates.append({
                "fingerprint": f"R10:{bt.id}",
                "rule_code": "REMITTANCE_BANK_DISCREPANCY",
                "exposure_bucket": "OUTSTANDING_RECEIVABLE",
                "title": f"Bank vs remittance discrepancy — {bt.reference or bt.description[:28]}",
                "reason": f"Bank transaction on {bt.txn_date.isoformat()} ({bt.description}) of R{bt.amount_zar:.2f} has status {bt.reconciliation_status}.",
                "financial_value_zar": zar(abs(bt.amount_zar)),
                "priority": "HIGH",
                "assigned_to": "Finance Manager",
                "recommended_action": "Reconcile bank statement deposit against eRA remittance batch and post variance adjustment.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=5),
                "branch_id": None,
                "provider_id": None,
                "scheme_code": None,
                "supporting_records": {"bank_txn_id": bt.id, "reference": bt.reference},
            })

    # RULE 11: Excessive credit notes, write-offs or unauthorised discounts
    for inv in invoices:
        leak_adj = zar(inv.write_off_zar + inv.credit_note_zar + (inv.discount_zar if not inv.discount_authorized else Decimal("0.00")))
        if leak_adj >= Decimal("350.00"):
            candidates.append({
                "fingerprint": f"R11:{inv.id}",
                "rule_code": "EXCESSIVE_WRITEOFF_DISCOUNT",
                "exposure_bucket": "CONFIRMED_LOSS",
                "title": f"Unauthorised discount / write-off — {inv.invoice_number}",
                "reason": f"Invoice {inv.invoice_number} carries R{leak_adj:.2f} in write-offs/credit notes or unauthorised discounts.",
                "financial_value_zar": leak_adj,
                "priority": "HIGH",
                "assigned_to": "Practice Manager",
                "recommended_action": "Review discount/write-off authority trail with practice owner and enforce approval limits.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=7),
                "branch_id": inv.branch_id,
                "provider_id": inv.provider_id,
                "scheme_code": inv.scheme_code,
                "supporting_records": {"invoice_id": inv.id, "write_off": zar_float(inv.write_off_zar), "discount": zar_float(inv.discount_zar)},
            })

    # RULE 12: Potentially duplicated billing entries (same patient + service_date + total_zar)
    dup_groups: dict[tuple[str, date, Decimal], list[Invoice]] = defaultdict(list)
    for inv in invoices:
        if inv.total_zar > 0 and inv.status != "WRITTEN_OFF":
            dup_groups[(inv.patient_id, inv.service_date, zar(inv.total_zar))].append(inv)
    for (pat_id, s_date, amt), grp in dup_groups.items():
        if len(grp) > 1:
            second = grp[1]
            candidates.append({
                "fingerprint": f"R12:{second.id}",
                "rule_code": "DUPLICATE_BILLING_ENTRY",
                "exposure_bucket": "CONFIRMED_LOSS",
                "title": f"Potential duplicate invoice — {second.invoice_number}",
                "reason": f"Invoices {', '.join(i.invoice_number for i in grp)} bill identical amount R{amt:.2f} for the same patient on {s_date.isoformat()}.",
                "financial_value_zar": amt,
                "priority": "MEDIUM",
                "assigned_to": "Billing Supervisor",
                "recommended_action": "Verify whether two distinct encounters occurred; if duplicated, issue credit note and reverse duplicate claim.",
                "requires_clinical_approval": False,
                "resolution_deadline": today + timedelta(days=5),
                "branch_id": second.branch_id,
                "provider_id": second.provider_id,
                "scheme_code": second.scheme_code,
                "supporting_records": {"invoice_ids": [i.id for i in grp], "invoice_numbers": [i.invoice_number for i in grp]},
            })

    created_count = 0
    updated_count = 0
    for c in candidates:
        fp = c["fingerprint"]
        if fp in existing_by_fp:
            ex = existing_by_fp[fp]
            if ex.status in {"OPEN", "IN_PROGRESS", "PENDING_APPROVAL"}:
                ex.financial_value_zar = c["financial_value_zar"]
                ex.reason = c["reason"]
                updated_count += 1
        else:
            ref = f"REV-{today.year}-{next_seq:04d}"
            next_seq += 1
            ex = LeakageException(
                tenant_id=tenant_id,
                ref_number=ref,
                fingerprint=fp,
                rule_code=c["rule_code"],
                exposure_bucket=c["exposure_bucket"],
                title=c["title"],
                reason=c["reason"],
                financial_value_zar=c["financial_value_zar"],
                verified_recovery_zar=Decimal("0.00"),
                priority=c["priority"],
                status="OPEN",
                assigned_to=c["assigned_to"],
                recommended_action=c["recommended_action"],
                requires_clinical_approval=c["requires_clinical_approval"],
                resolution_deadline=c["resolution_deadline"],
                branch_id=c["branch_id"],
                provider_id=c["provider_id"],
                scheme_code=c["scheme_code"],
                supporting_records=c["supporting_records"],
                audit_history=[
                    {
                        "timestamp": now_iso,
                        "actor": "Deterministic Leakage Engine",
                        "action": "DETECTED",
                        "note": f"Rule {c['rule_code']} flagged R{c['financial_value_zar']:.2f} ({c['exposure_bucket']}).",
                    }
                ],
            )
            db.add(ex)
            existing_by_fp[fp] = ex
            created_count += 1

    await db.flush()
    return {"created": created_count, "updated": updated_count, "total_scanned_rules": 12}
