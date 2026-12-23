from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.sa_utils import validate_sa_id
from app.core.security import create_access_token, effective_tenant_id, get_current_user, log_audit, verify_password
from app.models.domain import (
    AuditLog,
    Branch,
    Practice,
    Provider,
    RefIcd10Za,
    RefMedicalScheme,
    RefModifier,
    RefNappi,
    RefTariff,
    Tenant,
    TenantModule,
    TenantSpecialtyPack,
    User,
)
from app.services.specialty_packs import list_all_modules, list_all_specialty_packs
from app.services.switch_gateway import list_switch_adapters

router = APIRouter(tags=["Platform, Tenancy & SA Reference"])


class LoginRequest(BaseModel):
    email: str
    password: str


class ToggleRequest(BaseModel):
    is_enabled: bool


class SwitchConfigRequest(BaseModel):
    default_switch_provider: str


class BreakGlassRequest(BaseModel):
    resource_type: str
    resource_id: str
    reason: str


@router.post("/auth/login")
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    res = await db.execute(select(User).where(User.email == payload.email.strip().lower()))
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user)
    await log_audit(db, tenant_id=user.tenant_id, actor_user_id=user.id, action="USER_LOGIN", resource_type="USER", resource_id=user.id, request=request)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role, "tenant_id": user.tenant_id},
    }


@router.get("/auth/me")
async def me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tid))).scalar_one_or_none()
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    branches = (await db.execute(select(Branch).where(Branch.tenant_id == tid))).scalars().all()
    providers = (await db.execute(select(Provider).where(Provider.tenant_id == tid))).scalars().all()
    mods = (await db.execute(select(TenantModule).where(TenantModule.tenant_id == tid))).scalars().all()
    packs = (await db.execute(select(TenantSpecialtyPack).where(TenantSpecialtyPack.tenant_id == tid))).scalars().all()
    all_tenants = (await db.execute(select(Tenant))).scalars().all()

    return {
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role, "tenant_id": tid},
        "tenant": {"id": tenant.id, "name": tenant.name, "slug": tenant.slug, "deployment_mode": tenant.deployment_mode, "subscription_tier": tenant.subscription_tier} if tenant else None,
        "practice": {
            "id": practice.id, "trading_name": practice.trading_name, "legal_name": practice.legal_name,
            "bhf_pcns_number": practice.bhf_pcns_number, "vat_number": practice.vat_number,
            "dispensing_licence_no": practice.dispensing_licence_no, "default_switch_provider": practice.default_switch_provider,
        } if practice else None,
        "branches": [{"id": b.id, "name": b.name, "city": b.city, "province": b.province, "rooms_count": b.rooms_count} for b in branches],
        "providers": [
            {
                "id": p.id, "branch_id": p.branch_id, "title": p.title, "full_name": p.full_name,
                "hpcsa_number": p.hpcsa_number, "bhf_pcns_number": p.bhf_pcns_number,
                "bhf_discipline_code": p.bhf_discipline_code, "specialty_pack_code": p.specialty_pack_code,
                "hpcsa_expiry": p.hpcsa_expiry.isoformat() if p.hpcsa_expiry else None,
                "indemnity_expiry": p.indemnity_expiry.isoformat() if p.indemnity_expiry else None,
            }
            for p in providers
        ],
        "enabled_modules": [m.module_key for m in mods if m.is_enabled],
        "enabled_specialty_packs": [p.pack_code for p in packs if p.is_enabled],
        "accessible_tenants": [{"id": t.id, "name": t.name, "deployment_mode": t.deployment_mode, "subscription_tier": t.subscription_tier} for t in all_tenants],
    }


@router.get("/packages/catalog")
async def package_catalog(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    mods = {m.module_key: m.is_enabled for m in (await db.execute(select(TenantModule).where(TenantModule.tenant_id == tid))).scalars().all()}
    packs = {p.pack_code: p.is_enabled for p in (await db.execute(select(TenantSpecialtyPack).where(TenantSpecialtyPack.tenant_id == tid))).scalars().all()}
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    return {
        "modules": [{**m, "is_enabled": mods.get(m["key"], False)} for m in list_all_modules()],
        "specialty_packs": [{**p, "is_enabled": packs.get(p["code"], False)} for p in list_all_specialty_packs()],
        "switch_adapters": list_switch_adapters(),
        "active_switch_provider": practice.default_switch_provider if practice else "SIMULATOR",
    }


@router.patch("/packages/modules/{module_key}")
async def toggle_module(module_key: str, payload: ToggleRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    row = (await db.execute(select(TenantModule).where(TenantModule.tenant_id == tid, TenantModule.module_key == module_key))).scalar_one_or_none()
    if row:
        row.is_enabled = payload.is_enabled
    else:
        db.add(TenantModule(tenant_id=tid, module_key=module_key, is_enabled=payload.is_enabled))
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="TOGGLE_ERP_MODULE", resource_type="TENANT_MODULE", resource_id=module_key, metadata={"is_enabled": payload.is_enabled})
    return {"module_key": module_key, "is_enabled": payload.is_enabled}


@router.patch("/packages/specialties/{pack_code}")
async def toggle_specialty(pack_code: str, payload: ToggleRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    row = (await db.execute(select(TenantSpecialtyPack).where(TenantSpecialtyPack.tenant_id == tid, TenantSpecialtyPack.pack_code == pack_code))).scalar_one_or_none()
    if row:
        row.is_enabled = payload.is_enabled
    else:
        db.add(TenantSpecialtyPack(tenant_id=tid, pack_code=pack_code, is_enabled=payload.is_enabled))
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="TOGGLE_SPECIALTY_PACK", resource_type="SPECIALTY_PACK", resource_id=pack_code, metadata={"is_enabled": payload.is_enabled})
    return {"pack_code": pack_code, "is_enabled": payload.is_enabled}


@router.patch("/packages/switch-provider")
async def set_switch_provider(payload: SwitchConfigRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    tid = effective_tenant_id(user)
    practice = (await db.execute(select(Practice).where(Practice.tenant_id == tid))).scalars().first()
    if not practice:
        raise HTTPException(status_code=404, detail="Practice not found")
    practice.default_switch_provider = payload.default_switch_provider.upper()
    await log_audit(db, tenant_id=tid, actor_user_id=user.id, action="SWITCH_PROVIDER_UPDATED", resource_type="PRACTICE", resource_id=practice.id, metadata={"provider": practice.default_switch_provider})
    return {"default_switch_provider": practice.default_switch_provider}


@router.get("/reference/all")
async def reference_data(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    schemes = (await db.execute(select(RefMedicalScheme))).scalars().all()
    icds = (await db.execute(select(RefIcd10Za))).scalars().all()
    tariffs = (await db.execute(select(RefTariff))).scalars().all()
    mods = (await db.execute(select(RefModifier))).scalars().all()
    nappis = (await db.execute(select(RefNappi))).scalars().all()
    return {
        "schemes": [{"code": s.code, "name": s.name, "administrator": s.administrator, "avg_sla_days": s.avg_sla_days, "options": s.options} for s in schemes],
        "icd10_za": [
            {
                "code": i.code, "description": i.description, "is_external_cause": i.is_external_cause,
                "requires_external_cause": i.requires_external_cause, "is_pmb": i.is_pmb, "is_cdl": i.is_cdl,
                "gender_restriction": i.gender_restriction,
            }
            for i in icds
        ],
        "tariffs": [
            {
                "schedule": t.schedule, "discipline_code": t.discipline_code, "tariff_code": t.tariff_code,
                "description": t.description, "revenue_category": t.revenue_category,
                "scheme_rate_zar": float(t.scheme_rate_zar), "private_rate_zar": float(t.private_rate_zar),
                "requires_tooth": t.requires_tooth, "requires_time_units": t.requires_time_units,
                "requires_pre_auth": t.requires_pre_auth,
            }
            for t in tariffs
        ],
        "modifiers": [{"code": m.code, "description": m.description, "rule_type": m.rule_type, "factor": float(m.factor)} for m in mods],
        "nappi": [
            {"nappi_code": n.nappi_code, "product_name": n.product_name, "generic_name": n.generic_name, "schedule": n.schedule, "sep_zar": float(n.sep_zar), "dispensing_fee_zar": float(n.dispensing_fee_zar)}
            for n in nappis
        ],
    }


@router.get("/reference/validate-sa-id")
async def check_sa_id(id_number: str = Query(...)) -> dict[str, Any]:
    return dict(validate_sa_id(id_number))


@router.get("/audit/logs")
async def list_audit_logs(limit: int = 50, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    tid = effective_tenant_id(user)
    rows = (await db.execute(select(AuditLog).where(AuditLog.tenant_id == tid).order_by(AuditLog.created_at.desc()).limit(limit))).scalars().all()
    return [
        {
            "id": r.id, "action": r.action, "resource_type": r.resource_type, "resource_id": r.resource_id,
            "is_break_glass": r.is_break_glass, "break_glass_reason": r.break_glass_reason,
            "ip_address": r.ip_address, "details": r.details, "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/audit/break-glass")
async def trigger_break_glass(payload: BreakGlassRequest, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    if len(payload.reason.strip()) < 10:
        raise HTTPException(status_code=400, detail="POPIA Break-Glass emergency override requires a justification of at least 10 characters.")
    tid = effective_tenant_id(user)
    entry = await log_audit(
        db, tenant_id=tid, actor_user_id=user.id, action="POPIA_BREAK_GLASS_OVERRIDE",
        resource_type=payload.resource_type, resource_id=payload.resource_id,
        is_break_glass=True, break_glass_reason=payload.reason.strip(), request=request,
    )
    return {"audit_id": entry.id, "status": "LOGGED_AND_PRACTICE_MANAGER_ALERTED"}
