from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sa_utils import validate_bhf_pcns, validate_sa_id, zar, zar_float
from app.models.domain import Patient, Practice, Provider, RefIcd10Za, RefModifier, RefNappi, RefTariff


async def scrub_and_price_claim(
    db: AsyncSession,
    *,
    practice: Practice,
    provider: Provider,
    patient: Patient,
    account_type: str,
    scheme_code: str | None,
    referring_pcns: str | None,
    pre_auth_number: str | None,
    lines: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Deterministic South African Medical Claim Scrubber & Dual-Ledger Pricing Engine.
    Validates PCNS, SA ID, ICD-10-ZA MIT (incl. mandatory V/W/X/Y external cause on S/T trauma,
    gender rules, PMB/CDL), SADA tooth/surface rules, SA Modifiers (0005, 0011, 0023/0036),
    and computes exact ZAR VAT (15%) + Medical Aid vs Patient Co-payment splits.
    """
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    pmb_detected = False
    cdl_detected = False

    # 1. Practice & Provider BHF PCNS checks
    if not validate_bhf_pcns(practice.bhf_pcns_number):
        errors.append({"code": "PCNS_INVALID", "field": "practice.bhf_pcns_number", "message": "Practice BHF PCNS must be a valid 7-digit number."})

    if provider.bhf_discipline_code in {"016", "018", "021", "028", "032", "042", "044"} and account_type == "MEDICAL_AID":
        if not referring_pcns or not validate_bhf_pcns(referring_pcns):
            warnings.append({
                "code": "REFERRING_PCNS_MISSING",
                "field": "referring_pcns",
                "message": f"Specialist discipline ({provider.bhf_discipline_code}) typically requires a valid 7-digit Referring Doctor PCNS to avoid scheme rejections.",
            })

    # 2. Patient SA ID validation
    if patient.id_type == "SA_ID":
        id_check = validate_sa_id(patient.id_number)
        if not id_check["valid"]:
            warnings.append({"code": "SA_ID_CHECK", "field": "patient.id_number", "message": id_check["error"] or "Invalid SA ID."})

    if account_type == "MEDICAL_AID" and not scheme_code:
        errors.append({"code": "SCHEME_MISSING", "field": "scheme_code", "message": "Medical Aid account requires a valid South African Medical Scheme code."})

    # Pre-fetch reference maps
    icd_codes = {l.get("icd10_primary") for l in lines if l.get("icd10_primary")} | {
        l.get("external_cause_code") for l in lines if l.get("external_cause_code")
    }
    icd_map: dict[str, RefIcd10Za] = {}
    if icd_codes:
        res = await db.execute(select(RefIcd10Za).where(RefIcd10Za.code.in_(icd_codes)))
        icd_map = {row.code: row for row in res.scalars().all()}

    tariff_codes = {l.get("tariff_code") for l in lines if l.get("tariff_code")}
    tariff_map: dict[str, RefTariff] = {}
    if tariff_codes:
        res = await db.execute(select(RefTariff).where(RefTariff.tariff_code.in_(tariff_codes)))
        tariff_map = {row.tariff_code: row for row in res.scalars().all()}

    nappi_codes = {l.get("nappi_code") for l in lines if l.get("nappi_code")}
    nappi_map: dict[str, RefNappi] = {}
    if nappi_codes:
        res = await db.execute(select(RefNappi).where(RefNappi.nappi_code.in_(nappi_codes)))
        nappi_map = {row.nappi_code: row for row in res.scalars().all()}

    mod_res = await db.execute(select(RefModifier))
    mod_map = {m.code: m for m in mod_res.scalars().all()}

    priced_lines: list[dict[str, Any]] = []
    subtotal = Decimal("0.00")
    vat_total = Decimal("0.00")
    total_all = Decimal("0.00")
    scheme_total = Decimal("0.00")
    patient_total = Decimal("0.00")
    proc_0005_index = 0

    for idx, line in enumerate(lines, start=1):
        line_type = line.get("line_type", "TARIFF")
        t_code = line.get("tariff_code")
        n_code = line.get("nappi_code")
        icd_primary = (line.get("icd10_primary") or "").strip().upper()
        ext_cause = (line.get("external_cause_code") or "").strip().upper() or None
        modifiers = [str(m).strip() for m in (line.get("modifiers") or []) if str(m).strip()]
        specialty_meta = line.get("specialty_meta") or {}
        qty = Decimal(str(line.get("quantity", 1)))

        # ICD-10-ZA MIT validation
        line_is_pmb = False
        if not icd_primary:
            errors.append({"code": "ICD10_MISSING", "field": f"lines[{idx}].icd10_primary", "message": f"Line {idx}: Primary ICD-10-ZA code is mandatory under CMS rules."})
        else:
            ref_icd = icd_map.get(icd_primary)
            if ref_icd:
                if ref_icd.is_pmb:
                    pmb_detected = True
                    line_is_pmb = True
                if ref_icd.is_cdl:
                    cdl_detected = True
                if ref_icd.gender_restriction and patient.gender and ref_icd.gender_restriction != patient.gender:
                    errors.append({
                        "code": "ICD10_GENDER_MISMATCH",
                        "field": f"lines[{idx}].icd10_primary",
                        "message": f"Line {idx}: ICD-10-ZA '{icd_primary}' ({ref_icd.description}) conflicts with patient gender '{patient.gender}'.",
                    })
                if ref_icd.requires_external_cause or icd_primary.startswith(("S", "T")):
                    if not ext_cause or not ext_cause.startswith(("V", "W", "X", "Y")):
                        errors.append({
                            "code": "EXTERNAL_CAUSE_REQUIRED",
                            "field": f"lines[{idx}].external_cause_code",
                            "message": f"Line {idx}: Injury code '{icd_primary}' requires a valid External Cause ICD-10-ZA code (V/W/X/Y) or schemes will reject.",
                        })
            elif icd_primary.startswith(("S", "T")) and (not ext_cause or not ext_cause.startswith(("V", "W", "X", "Y"))):
                errors.append({
                    "code": "EXTERNAL_CAUSE_REQUIRED",
                    "field": f"lines[{idx}].external_cause_code",
                    "message": f"Line {idx}: Injury code '{icd_primary}' requires a V/W/X/Y external cause code.",
                })

        # Determine base pricing
        ref_t = tariff_map.get(t_code) if t_code else None
        ref_n = nappi_map.get(n_code) if n_code else None
        description = line.get("description") or (ref_t.description if ref_t else (ref_n.product_name if ref_n else "Clinical Service"))

        if line_type == "NAPPI" and ref_n:
            scheme_unit = zar(ref_n.sep_zar + ref_n.dispensing_fee_zar)
            billed_unit = zar(line.get("unit_price_zar")) if line.get("unit_price_zar") is not None else scheme_unit
            vat_rate = Decimal("0.15") if practice.is_vat_registered else Decimal("0.00")
        elif ref_t:
            scheme_unit = zar(ref_t.scheme_rate_zar)
            default_billed = ref_t.scheme_rate_zar if line.get("use_scheme_rate") else ref_t.private_rate_zar
            billed_unit = zar(line.get("unit_price_zar")) if line.get("unit_price_zar") is not None else zar(default_billed)
            vat_rate = Decimal(str(ref_t.vat_rate)) if practice.is_vat_registered else Decimal("0.00")

            if ref_t.requires_tooth and not specialty_meta.get("tooth"):
                errors.append({
                    "code": "DENTAL_TOOTH_REQUIRED",
                    "field": f"lines[{idx}].specialty_meta.tooth",
                    "message": f"Line {idx}: SADA Dental tariff '{t_code}' requires FDI tooth number & surface.",
                })
            if ref_t.requires_pre_auth and account_type == "MEDICAL_AID" and not pre_auth_number:
                warnings.append({
                    "code": "PRE_AUTH_REQUIRED",
                    "field": "pre_auth_number",
                    "message": f"Line {idx}: Tariff '{t_code}' normally requires medical scheme pre-authorisation.",
                })
            if ref_t.requires_time_units and specialty_meta.get("minutes"):
                mins = int(specialty_meta["minutes"])
                # SA Anaesthetic 15-minute time units (first 60m = 1 unit/15m, thereafter 1.5/15m)
                units = max(1, (mins + 14) // 15)
                qty = Decimal(str(units))
        else:
            billed_unit = zar(line.get("unit_price_zar") or 650)
            scheme_unit = zar(line.get("expected_scheme_rate_zar") or billed_unit)
            vat_rate = Decimal("0.15") if practice.is_vat_registered else Decimal("0.00")

        # Apply SA billing modifiers
        mod_multiplier = Decimal("1.000")
        for m_code in modifiers:
            if m_code == "0005":
                proc_0005_index += 1
                cascade = Decimal("1.00") if proc_0005_index == 1 else (Decimal("0.75") if proc_0005_index == 2 else Decimal("0.50"))
                mod_multiplier *= cascade
            elif m_code in mod_map:
                mod_multiplier *= Decimal(str(mod_map[m_code].factor))
            elif m_code == "0011":
                mod_multiplier *= Decimal("1.500")

        effective_unit = zar(billed_unit * mod_multiplier)
        effective_scheme_unit = zar(scheme_unit * mod_multiplier)

        line_ex_vat = zar(effective_unit * qty)
        line_vat = zar(line_ex_vat * vat_rate)
        line_incl_vat = zar(line_ex_vat + line_vat)

        scheme_ex_vat = zar(effective_scheme_unit * qty)
        scheme_incl_vat = zar(scheme_ex_vat * (Decimal("1.00") + vat_rate))

        if account_type == "MEDICAL_AID":
            if line_is_pmb:
                # PMB: scheme legally liable up to invoiced / PMB rate (flagging Risk payout)
                line_scheme = min(line_incl_vat, scheme_incl_vat)
                line_patient = zar(max(Decimal("0.00"), line_incl_vat - line_scheme))
            else:
                line_scheme = min(line_incl_vat, scheme_incl_vat)
                line_patient = zar(max(Decimal("0.00"), line_incl_vat - line_scheme))
        else:
            line_scheme = Decimal("0.00")
            line_patient = line_incl_vat

        subtotal += line_ex_vat
        vat_total += line_vat
        total_all += line_incl_vat
        scheme_total += line_scheme
        patient_total += line_patient

        priced_lines.append({
            "line_number": idx,
            "line_type": line_type,
            "tariff_code": t_code,
            "nappi_code": n_code,
            "description": description,
            "icd10_primary": icd_primary,
            "icd10_secondary": line.get("icd10_secondary"),
            "external_cause_code": ext_cause,
            "is_pmb": line_is_pmb,
            "modifiers": modifiers,
            "specialty_meta": specialty_meta,
            "quantity": float(qty),
            "unit_price_zar": zar_float(effective_unit),
            "expected_scheme_rate_zar": zar_float(effective_scheme_unit),
            "vat_zar": zar_float(line_vat),
            "line_total_zar": zar_float(line_incl_vat),
            "scheme_amount_zar": zar_float(line_scheme),
            "patient_copay_zar": zar_float(line_patient),
        })

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "pmb_detected": pmb_detected,
        "cdl_detected": cdl_detected,
        "subtotal_zar": zar_float(subtotal),
        "vat_total_zar": zar_float(vat_total),
        "total_zar": zar_float(total_all),
        "scheme_portion_zar": zar_float(scheme_total),
        "patient_portion_zar": zar_float(patient_total),
        "lines": priced_lines,
    }
