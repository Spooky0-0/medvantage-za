from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ==============================================================================
# 1. MULTI-TENANCY, PACKAGING, SPECIALTY NICHE PACKS & POPIA AUDIT
# ==============================================================================
class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    deployment_mode: Mapped[str] = mapped_column(String(32), default="INTEGRATED")  # INTEGRATED | STANDALONE | BILLING_BUREAU
    subscription_tier: Mapped[str] = mapped_column(String(40), default="ENTERPRISE_INTELLIGENCE")
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Practice(Base):
    __tablename__ = "practices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    legal_name: Mapped[str] = mapped_column(String(180), nullable=False)
    trading_name: Mapped[str] = mapped_column(String(180), nullable=False)
    bhf_pcns_number: Mapped[str] = mapped_column(String(7), nullable=False)
    bhf_discipline_code: Mapped[str] = mapped_column(String(4), default="014")
    vat_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_vat_registered: Mapped[bool] = mapped_column(Boolean, default=True)
    dispensing_licence_no: Mapped[str | None] = mapped_column(String(40), nullable=True)
    default_switch_provider: Mapped[str] = mapped_column(String(32), default="SIMULATOR")  # SIMULATOR | HEALTHBRIDGE | MEDISWITCH | MEDIKREDIT
    switch_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    practice_id: Mapped[str] = mapped_column(String(36), ForeignKey("practices.id"), index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    city: Mapped[str] = mapped_column(String(80), default="Johannesburg")
    province: Mapped[str] = mapped_column(String(60), default="Gauteng")
    address: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    rooms_count: Mapped[int] = mapped_column(Integer, default=4)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="PRACTICE_OWNER")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Provider(Base):
    __tablename__ = "providers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    practice_id: Mapped[str] = mapped_column(String(36), ForeignKey("practices.id"))
    branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"))
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(20), default="Dr")
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    hpcsa_number: Mapped[str] = mapped_column(String(32), nullable=False)
    bhf_pcns_number: Mapped[str] = mapped_column(String(7), nullable=False)
    bhf_discipline_code: Mapped[str] = mapped_column(String(4), default="014")
    specialty_pack_code: Mapped[str] = mapped_column(String(48), default="gp_primary")
    default_slot_minutes: Mapped[int] = mapped_column(Integer, default=20)
    commission_rate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("65.00"))
    commission_basis: Mapped[str] = mapped_column(String(24), default="COLLECTIONS")  # COLLECTIONS | BILLINGS
    indemnity_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    hpcsa_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class TenantModule(Base):
    __tablename__ = "tenant_modules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    module_key: Mapped[str] = mapped_column(String(64), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class TenantSpecialtyPack(Base):
    __tablename__ = "tenant_specialty_packs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    pack_code: Mapped[str] = mapped_column(String(64), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_break_glass: Mapped[bool] = mapped_column(Boolean, default=False)
    break_glass_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str] = mapped_column(String(64), default="127.0.0.1")
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


# ==============================================================================
# 2. SOUTH AFRICAN MASTER REFERENCE DATA (SCHEMES, ICD-10-ZA, TARIFFS, NAPPI)
# ==============================================================================
class RefMedicalScheme(Base):
    __tablename__ = "ref_medical_schemes"

    code: Mapped[str] = mapped_column(String(24), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    administrator: Mapped[str] = mapped_column(String(120), nullable=False)
    switch_destination: Mapped[str] = mapped_column(String(32), nullable=False)
    avg_sla_days: Mapped[int] = mapped_column(Integer, default=14)
    options: Mapped[list[str]] = mapped_column(JSON, default=list)


class RefIcd10Za(Base):
    __tablename__ = "ref_icd10_za"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    is_valid_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    is_external_cause: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_external_cause: Mapped[bool] = mapped_column(Boolean, default=False)
    is_pmb: Mapped[bool] = mapped_column(Boolean, default=False)
    is_cdl: Mapped[bool] = mapped_column(Boolean, default=False)
    gender_restriction: Mapped[str | None] = mapped_column(String(1), nullable=True)  # M | F | None


class RefTariff(Base):
    __tablename__ = "ref_tariffs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    schedule: Mapped[str] = mapped_column(String(32), index=True)  # RPL_SAMA | SADA | SAOA | SASP | ANAESTH | COIDA
    discipline_code: Mapped[str] = mapped_column(String(4), index=True)
    tariff_code: Mapped[str] = mapped_column(String(16), index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    revenue_category: Mapped[str] = mapped_column(String(48), default="CONSULTATION")
    scheme_rate_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    private_rate_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    requires_tooth: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_time_units: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_pre_auth: Mapped[bool] = mapped_column(Boolean, default=False)
    vat_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.15"))


class RefModifier(Base):
    __tablename__ = "ref_modifiers"

    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)  # MULTIPLIER | PERCENTAGE | TIME_UNIT
    factor: Mapped[Decimal] = mapped_column(Numeric(6, 3), default=Decimal("1.000"))


class RefNappi(Base):
    __tablename__ = "ref_nappi"

    nappi_code: Mapped[str] = mapped_column(String(12), primary_key=True)
    product_name: Mapped[str] = mapped_column(String(180), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(160), default="")
    schedule: Mapped[str] = mapped_column(String(16), default="CONSUMABLE")  # S0..S6 | CONSUMABLE
    pack_size: Mapped[int] = mapped_column(Integer, default=1)
    sep_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    dispensing_fee_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))


# ==============================================================================
# 3. PATIENT MASTER INDEX (MPI), POPIA CONSENTS & SCHEDULING
# ==============================================================================
class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    file_number: Mapped[str] = mapped_column(String(32), index=True)
    id_type: Mapped[str] = mapped_column(String(16), default="SA_ID")
    id_number: Mapped[str] = mapped_column(String(32), index=True)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[str] = mapped_column(String(8), default="F")
    phone_mobile: Mapped[str] = mapped_column(String(32), default="")
    email: Mapped[str] = mapped_column(String(140), default="")
    account_type: Mapped[str] = mapped_column(String(24), default="MEDICAL_AID")  # MEDICAL_AID | PRIVATE_CASH | COIDA | RAF | CORPORATE
    guarantor_name: Mapped[str] = mapped_column(String(140), default="")
    employer_name: Mapped[str | None] = mapped_column(String(140), nullable=True)
    coida_claim_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    allergies: Mapped[list[str]] = mapped_column(JSON, default=list)
    chronic_conditions: Mapped[list[str]] = mapped_column(JSON, default=list)
    popia_consent_granted: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PatientMedicalAid(Base):
    __tablename__ = "patient_medical_aids"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id"), index=True)
    scheme_code: Mapped[str] = mapped_column(String(24), ForeignKey("ref_medical_schemes.code"))
    scheme_name: Mapped[str] = mapped_column(String(120), nullable=False)
    option_name: Mapped[str] = mapped_column(String(120), nullable=False)
    membership_number: Mapped[str] = mapped_column(String(48), nullable=False)
    dependant_code: Mapped[str] = mapped_column(String(4), default="00")
    main_member_name: Mapped[str] = mapped_column(String(140), default="")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    last_mbv_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_mbv_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"), index=True)
    provider_id: Mapped[str] = mapped_column(String(36), ForeignKey("providers.id"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id"), index=True)
    room_name: Mapped[str] = mapped_column(String(48), default="Room 1")
    appointment_type: Mapped[str] = mapped_column(String(48), default="STANDARD_CONSULT")
    specialty_pack_code: Mapped[str] = mapped_column(String(48), default="gp_primary")
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=20)
    actual_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_value_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("650.00"))
    status: Mapped[str] = mapped_column(String(24), default="BOOKED", index=True)
    # BOOKED | CONFIRMED | ARRIVED | TRIAGE | IN_CONSULT | BILLING | COMPLETED | DEPARTED | NO_SHOW | CANCELLED
    reason: Mapped[str] = mapped_column(String(255), default="")
    reminder_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    is_recall: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# 4. MODULAR CLINICAL EMR (APPEND-ONLY SIGNED NOTES + SPECIALTY WIDGETS)
# ==============================================================================
class ClinicalEncounter(Base):
    __tablename__ = "clinical_encounters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"))
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id"), index=True)
    provider_id: Mapped[str] = mapped_column(String(36), ForeignKey("providers.id"))
    appointment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("appointments.id"), nullable=True)
    specialty_pack_code: Mapped[str] = mapped_column(String(48), default="gp_primary")
    encounter_date: Mapped[date] = mapped_column(Date, default=date.today, index=True)
    chief_complaint: Mapped[str] = mapped_column(String(255), default="")
    subjective: Mapped[str] = mapped_column(Text, default="")
    objective: Mapped[str] = mapped_column(Text, default="")
    assessment: Mapped[str] = mapped_column(Text, default="")
    plan: Mapped[str] = mapped_column(Text, default="")
    icd10_codes: Mapped[list[str]] = mapped_column(JSON, default=list)
    vitals: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    specialty_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    prescriptions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="DRAFT")  # DRAFT | SIGNED
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ClinicalAddendum(Base):
    __tablename__ = "clinical_addenda"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    encounter_id: Mapped[str] = mapped_column(String(36), ForeignKey("clinical_encounters.id"), index=True)
    provider_id: Mapped[str] = mapped_column(String(36), ForeignKey("providers.id"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# 5. SA BILLING, DUAL-LEDGER, EDI SWITCHING, eRA & BANK RECONCILIATION
# ==============================================================================
class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    practice_id: Mapped[str] = mapped_column(String(36), ForeignKey("practices.id"))
    branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id"), index=True)
    provider_id: Mapped[str] = mapped_column(String(36), ForeignKey("providers.id"), index=True)
    appointment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("appointments.id"), nullable=True, index=True)
    encounter_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("clinical_encounters.id"), nullable=True)
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    service_date: Mapped[date] = mapped_column(Date, index=True)
    account_type: Mapped[str] = mapped_column(String(24), default="MEDICAL_AID")
    scheme_code: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    scheme_option: Mapped[str | None] = mapped_column(String(120), nullable=True)
    referring_pcns: Mapped[str | None] = mapped_column(String(7), nullable=True)
    pre_auth_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    appointment_type: Mapped[str] = mapped_column(String(48), default="STANDARD_CONSULT")
    revenue_category: Mapped[str] = mapped_column(String(48), default="CONSULTATION")
    subtotal_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    vat_total_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    discount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    credit_note_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    write_off_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    scheme_portion_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    patient_portion_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    scheme_paid_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    patient_paid_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    direct_consumable_cost_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), default="FINALIZED", index=True)
    # DRAFT | FINALIZED | SWITCHED | PARTIAL | PAID | REJECTED | WRITTEN_OFF
    discount_authorized: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(String(36), ForeignKey("invoices.id"), index=True)
    line_number: Mapped[int] = mapped_column(Integer, default=1)
    line_type: Mapped[str] = mapped_column(String(16), default="TARIFF")  # TARIFF | NAPPI | LAB | FACILITY
    tariff_code: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    nappi_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    icd10_primary: Mapped[str | None] = mapped_column(String(16), nullable=True)
    icd10_secondary: Mapped[str | None] = mapped_column(String(16), nullable=True)
    external_cause_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_pmb: Mapped[bool] = mapped_column(Boolean, default=False)
    modifiers: Mapped[list[str]] = mapped_column(JSON, default=list)
    specialty_meta: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    quantity: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("1.00"))
    unit_price_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    expected_scheme_rate_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    vat_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    line_total_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    scheme_amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    patient_copay_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    actual_scheme_paid_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))


class EdiClaim(Base):
    __tablename__ = "edi_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(String(36), ForeignKey("invoices.id"), index=True)
    switch_provider: Mapped[str] = mapped_column(String(32), default="SIMULATOR")
    claim_mode: Mapped[str] = mapped_column(String(16), default="RTCC")
    switch_reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    scheme_code: Mapped[str] = mapped_column(String(24), index=True)
    scheme_option: Mapped[str] = mapped_column(String(120), default="")
    submitted_amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    approved_amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    paid_amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    patient_liability_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)
    # PENDING | ACCEPTED | PARTIAL | REJECTED | PAID | RESUBMITTED | REVERSED
    rejection_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_pmb_exception: Mapped[bool] = mapped_column(Boolean, default=False)
    resubmission_count: Mapped[int] = mapped_column(Integer, default=0)
    pre_auth_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    service_date: Mapped[date] = mapped_column(Date, index=True)
    submission_deadline: Mapped[date] = mapped_column(Date, index=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    turnaround_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    invoice_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoices.id"), nullable=True, index=True)
    patient_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("patients.id"), nullable=True)
    payer_type: Mapped[str] = mapped_column(String(24), default="PATIENT")  # PATIENT | MEDICAL_AID | CORPORATE | COIDA | RAF
    method: Mapped[str] = mapped_column(String(24), default="CARD")  # CASH | CARD | EFT | PAYFAST | YOCO | SNAPSCAN | PAYSHAP | ERA_EFT
    amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reference: Mapped[str] = mapped_column(String(80), default="")
    is_allocated: Mapped[bool] = mapped_column(Boolean, default=True)
    bank_reconciled: Mapped[bool] = mapped_column(Boolean, default=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class BankTransaction(Base):
    __tablename__ = "bank_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    txn_date: Mapped[date] = mapped_column(Date, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[str] = mapped_column(String(80), default="")
    amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    matched_payment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("payments.id"), nullable=True)
    reconciliation_status: Mapped[str] = mapped_column(String(24), default="MATCHED")  # MATCHED | UNALLOCATED | DISCREPANCY


# ==============================================================================
# 6. INVENTORY, CONSUMABLES & PROCEDURE COSTING INTELLIGENCE
# ==============================================================================
class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"), index=True)
    sku: Mapped[str] = mapped_column(String(48), index=True)
    barcode: Mapped[str] = mapped_column(String(64), default="")
    nappi_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="CONSUMABLE")
    brand: Mapped[str] = mapped_column(String(80), default="")
    supplier_name: Mapped[str] = mapped_column(String(120), default="")
    alt_supplier_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    alt_supplier_price_zar: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    schedule: Mapped[str] = mapped_column(String(16), default="CONSUMABLE")  # S0..S6 | CONSUMABLE
    storage_location: Mapped[str] = mapped_column(String(80), default="Main Store")
    unit_cost_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    prev_unit_cost_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    selling_price_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    min_level: Mapped[int] = mapped_column(Integer, default=10)
    max_level: Mapped[int] = mapped_column(Integer, default=100)
    days_since_last_move: Mapped[int] = mapped_column(Integer, default=5)
    is_dispensing_med: Mapped[bool] = mapped_column(Boolean, default=False)


class StockBatch(Base):
    __tablename__ = "stock_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    item_id: Mapped[str] = mapped_column(String(36), ForeignKey("inventory_items.id"), index=True)
    batch_number: Mapped[str] = mapped_column(String(48), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    unit_cost_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    received_at: Mapped[date] = mapped_column(Date, default=date.today)


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    item_id: Mapped[str] = mapped_column(String(36), ForeignKey("inventory_items.id"), index=True)
    movement_type: Mapped[str] = mapped_column(String(24), nullable=False)  # RECEIVE | DISPENSE | PROCEDURE_USE | WASTAGE | STOCKTAKE_VAR
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    reference: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ProcedureConsumable(Base):
    __tablename__ = "procedure_consumables"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    tariff_code: Mapped[str] = mapped_column(String(16), index=True)
    item_id: Mapped[str] = mapped_column(String(36), ForeignKey("inventory_items.id"))
    qty_per_procedure: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("1.00"))


# ==============================================================================
# 7. PRACTICE PROFITABILITY, EXPENSES & BUDGETS
# ==============================================================================
class OperatingExpense(Base):
    __tablename__ = "operating_expenses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    branch_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("branches.id"), nullable=True)
    expense_date: Mapped[date] = mapped_column(Date, index=True)
    category: Mapped[str] = mapped_column(String(48), index=True)
    # SALARIES | RENT_UTILITIES | EQUIPMENT_MAINT | CONSUMABLES | ADMIN_BILLING | MARKETING | SOFTWARE
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    vendor: Mapped[str] = mapped_column(String(120), default="")
    amount_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_paid: Mapped[bool] = mapped_column(Boolean, default=True)
    is_fixed: Mapped[bool] = mapped_column(Boolean, default=True)


class BudgetTarget(Base):
    __tablename__ = "budget_targets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    month_key: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
    revenue_budget_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    opex_budget_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    net_profit_budget_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))


# ==============================================================================
# 8. REVENUE LEAKAGE ENGINE, COLLECTIONS, CUSTOM REPORTS & STANDALONE IMPORTS
# ==============================================================================
class LeakageException(Base):
    __tablename__ = "leakage_exceptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    ref_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(128), index=True)  # Prevents double-counting across re-scans
    rule_code: Mapped[str] = mapped_column(String(48), index=True)
    exposure_bucket: Mapped[str] = mapped_column(String(32), index=True)
    # CONFIRMED_LOSS | OUTSTANDING_RECEIVABLE | POTENTIAL_RECOVERY | ESTIMATED_MISSED_REVENUE
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    financial_value_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    verified_recovery_zar: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    priority: Mapped[str] = mapped_column(String(16), default="HIGH")  # CRITICAL | HIGH | MEDIUM | LOW
    status: Mapped[str] = mapped_column(String(24), default="OPEN", index=True)
    # OPEN | IN_PROGRESS | PENDING_APPROVAL | RESOLVED | RECOVERED | WRITTEN_OFF | DISMISSED
    assigned_to: Mapped[str] = mapped_column(String(120), default="Unassigned")
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    requires_clinical_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution_deadline: Mapped[date] = mapped_column(Date)
    branch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    provider_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    scheme_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    supporting_records: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    audit_history: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class DebtorFollowup(Base):
    __tablename__ = "debtor_followups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(String(36), ForeignKey("invoices.id"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id"))
    assigned_staff: Mapped[str] = mapped_column(String(120), default="Collections Desk")
    action_type: Mapped[str] = mapped_column(String(32), default="REMINDER")  # REMINDER | PAYMENT_LINK | ARRANGEMENT | PHONE_CALL | HANDOVER
    channel: Mapped[str] = mapped_column(String(24), default="WHATSAPP")
    status: Mapped[str] = mapped_column(String(24), default="SCHEDULED")  # SCHEDULED | SENT | PROMISE_TO_PAY | PAID | ESCALATED
    arrangement_monthly_zar: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    payment_link_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    next_followup_date: Mapped[date] = mapped_column(Date, default=date.today)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SavedReport(Base):
    __tablename__ = "saved_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    schedule_cron: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), default="Practice Owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class StandaloneImportJob(Base):
    __tablename__ = "standalone_import_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    dataset_type: Mapped[str] = mapped_column(String(40), nullable=False)  # BILLING | CLAIMS | APPOINTMENTS | DEBTORS | BANK | INVENTORY | EXPENSES
    source_system: Mapped[str] = mapped_column(String(64), default="External PMS CSV")
    filename: Mapped[str] = mapped_column(String(180), default="upload.csv")
    mapping_config: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    imported_rows: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, default=0)
    reconciliation_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="COMPLETED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
