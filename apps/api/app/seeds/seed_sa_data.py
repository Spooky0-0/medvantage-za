from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import random

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sa_utils import generate_valid_sa_id, zar
from app.core.security import hash_password
from app.models.domain import (
    Appointment,
    AuditLog,
    BankTransaction,
    Branch,
    BudgetTarget,
    ClinicalEncounter,
    DebtorFollowup,
    EdiClaim,
    InventoryItem,
    Invoice,
    InvoiceLine,
    OperatingExpense,
    Patient,
    PatientMedicalAid,
    Payment,
    Practice,
    ProcedureConsumable,
    Provider,
    RefIcd10Za,
    RefMedicalScheme,
    RefModifier,
    RefNappi,
    RefTariff,
    SavedReport,
    StockBatch,
    StockMovement,
    Tenant,
    TenantModule,
    TenantSpecialtyPack,
    User,
)
from app.services.leakage_engine import run_leakage_audit
from app.services.specialty_packs import ERP_MODULES, SPECIALTY_PACKS


async def seed_database(db: AsyncSession) -> None:
    existing = (await db.execute(select(Tenant))).scalars().first()
    if existing:
        return

    rng = random.Random(202607)
    today = date.today()

    # ==========================================================================
    # 1. SOUTH AFRICAN MASTER REFERENCE DATA
    # ==========================================================================
    schemes_data = [
        ("DISC", "Discovery Health Medical Scheme", "Discovery Health", "DHMS01", 11, ["Executive", "Comprehensive", "Priority", "Saver", "Smart", "KeyCare Plus"]),
        ("BONI", "Bonitas Medical Fund", "Medscheme", "BONI01", 16, ["BonComprehensive", "BonClassic", "BonStandard", "BonSave", "BonFit"]),
        ("GEMS", "Government Employees Medical Scheme", "Metropolitan Health", "GEMS01", 21, ["Emerald", "Ruby", "Beryl", "Sapphire", "Tanzanite One"]),
        ("MOME", "Momentum Medical Scheme", "Momentum Health Solutions", "MOME01", 14, ["Summit", "Extender", "Incentive", "Custom", "Ingwe"]),
        ("MEDI", "Medihelp Medical Scheme", "Medihelp", "MEDI01", 15, ["MedElite", "MedPrime", "MedVital", "MedAdd"]),
        ("BEST", "Bestmed Medical Scheme", "Bestmed", "BEST01", 13, ["Pace 4", "Pace 2", "Beat 3", "Beat 2", "Rhythm 1"]),
    ]
    for code, name, admin, dest, sla, opts in schemes_data:
        db.add(RefMedicalScheme(code=code, name=name, administrator=admin, switch_destination=dest, avg_sla_days=sla, options=opts))

    icd10_data = [
        ("J06.9", "Acute upper respiratory infection, unspecified", True, False, False, False, False, None),
        ("I10", "Essential (primary) hypertension", True, False, False, True, True, None),
        ("E11.9", "Type 2 diabetes mellitus without complications", True, False, False, True, True, None),
        ("J45.9", "Asthma, unspecified", True, False, False, True, True, None),
        ("K02.1", "Dental caries of dentine", True, False, False, False, False, None),
        ("K05.1", "Chronic gingivitis", True, False, False, False, False, None),
        ("H52.1", "Myopia (short-sightedness)", True, False, False, False, False, None),
        ("H52.2", "Astigmatism", True, False, False, False, False, None),
        ("M54.5", "Low back pain", True, False, False, False, False, None),
        ("F32.1", "Moderate depressive episode", True, False, False, True, False, None),
        ("O80.0", "Spontaneous vertex delivery (Obstetric)", True, False, False, True, False, "F"),
        ("S93.4", "Sprain and strain of ankle (Injury — External Cause Mandatory)", True, False, True, False, False, None),
        ("S61.0", "Open wound of finger(s) without damage to nail (Injury)", True, False, True, False, False, None),
        ("W19.9", "Unspecified fall, unspecified place (External Cause)", False, True, False, False, False, None),
        ("W25.9", "Contact with sharp glass (External Cause)", False, True, False, False, False, None),
        ("V89.2", "Person injured in unspecified motor-vehicle accident (External Cause)", False, True, False, False, False, None),
        ("Z00.0", "General medical examination / Occupational Fitness", True, False, False, False, False, None),
    ]
    for code, desc, prim, ext, req_ext, pmb, cdl, gen in icd10_data:
        db.add(RefIcd10Za(code=code, description=desc, is_valid_primary=prim, is_external_cause=ext, requires_external_cause=req_ext, is_pmb=pmb, is_cdl=cdl, gender_restriction=gen))

    tariffs_data = [
        ("RPL_SAMA", "014", "0190", "GP Consultation — Standard (15-20 min)", "CONSULTATION", "520.00", "680.00", False, False, False),
        ("RPL_SAMA", "014", "0191", "GP Consultation — Intermediate / Chronic", "CONSULTATION", "640.00", "850.00", False, False, False),
        ("RPL_SAMA", "014", "0192", "GP Consultation — Extended Complex", "CONSULTATION", "810.00", "1100.00", False, False, False),
        ("RPL_SAMA", "014", "0206", "Minor Surgical / Wound Suturing Procedure", "PROCEDURE", "980.00", "1450.00", False, False, False),
        ("SADA", "054", "8101", "Dental Comprehensive Oral Examination", "DENTAL", "490.00", "650.00", False, False, False),
        ("SADA", "054", "8159", "Dental Prophylaxis / Scale & Polish", "DENTAL", "620.00", "820.00", False, False, False),
        ("SADA", "054", "8341", "Resin Composite Restoration — 1 Surface Posterior", "DENTAL", "940.00", "1320.00", True, False, False),
        ("SADA", "054", "8342", "Resin Composite Restoration — 2 Surfaces Posterior", "DENTAL", "1180.00", "1650.00", True, False, False),
        ("SADA", "054", "8401", "Porcelain / Zirconia Crown (Excl. Lab)", "DENTAL", "3600.00", "4950.00", True, False, True),
        ("SAOA", "070", "11001", "Comprehensive Optometric Visual Examination", "OPTOMETRY", "580.00", "750.00", False, False, False),
        ("SAOA", "070", "11201", "Single Vision Anti-Reflective Lens Pair", "OPTOMETRY", "1450.00", "1950.00", False, False, False),
        ("RPL_SAMA", "032", "0190S", "Paediatric Specialist Consultation", "SPECIALIST", "1150.00", "1680.00", False, False, False),
        ("RPL_SAMA", "032", "1232", "Specialist ECG & Cardiac Evaluation", "PROCEDURE", "780.00", "1150.00", False, False, False),
        ("SASP", "072", "72701", "Physiotherapy Comprehensive Evaluation & Rehab (45m)", "ALLIED_HEALTH", "610.00", "790.00", False, False, False),
        ("SASP", "072", "72501", "Physiotherapy Manual Mobilisation & Dry Needling", "ALLIED_HEALTH", "520.00", "690.00", False, False, False),
        ("ANAESTH", "010", "0023", "Anaesthetic Time Units (Per 15-min Unit)", "THEATRE_ANAESTH", "420.00", "890.00", False, True, True),
        ("RPL_SAMA", "058", "58001", "Day Clinic Aesthetic / Minor Theatre Facility Fee", "AESTHETICS_FACILITY", "2400.00", "3200.00", False, False, True),
    ]
    for sch, disc, code, desc, cat, sr, pr, tooth, tu, pa in tariffs_data:
        db.add(RefTariff(
            schedule=sch, discipline_code=disc, tariff_code=code, description=desc,
            revenue_category=cat, scheme_rate_zar=Decimal(sr), private_rate_zar=Decimal(pr),
            requires_tooth=tooth, requires_time_units=tu, requires_pre_auth=pa,
        ))

    modifiers_data = [
        ("0005", "Multiple Surgical Procedures (Cascade 100% / 75% / 50%)", "CASCADE", Decimal("0.750")),
        ("0011", "Emergency / After-Hours Consultation or Procedure (+50%)", "MULTIPLIER", Decimal("1.500")),
        ("0018", "Surgical Assistant (20% of Principal Surgeon)", "MULTIPLIER", Decimal("0.200")),
        ("0023", "Anaesthetic Time Unit Modifier", "TIME_UNIT", Decimal("1.000")),
        ("0036", "Anaesthetic BMI > 35 / High-Risk ASA Modifier (+50%)", "MULTIPLIER", Decimal("1.500")),
    ]
    for code, desc, rtype, fac in modifiers_data:
        db.add(RefModifier(code=code, description=desc, rule_type=rtype, factor=fac))

    nappi_data = [
        ("708214001", "Augmentin 1g Tabs (10s)", "Amoxicillin / Clavulanic Acid", "S4", 10, "148.50", "42.00"),
        ("719842001", "Voltaren 75mg/3ml Ampoule", "Diclofenac Sodium Injection", "S3", 1, "38.20", "18.50"),
        ("705112002", "Vaxigrip Tetra Flu Vaccine 0.5ml", "Influenza Vaccine", "S4", 1, "165.00", "45.00"),
        ("831004001", "3M Filtek Z350 Dental Composite Syringe", "Dental Resin Composite", "CONSUMABLE", 1, "620.00", "0.00"),
        ("840120001", "Lignocaine 2% + Adrenaline Dental Cartridge", "Local Anaesthetic", "S4", 1, "24.50", "8.00"),
        ("712345001", "Dormicum 5mg/5ml Injection (Controlled)", "Midazolam", "S5", 1, "64.00", "22.00"),
        ("712998001", "Morphine Sulphate 10mg/ml Ampoule (Controlled)", "Morphine Sulphate", "S6", 1, "48.00", "24.00"),
        ("892100001", "Sterile Suture Pack 3-0 Nylon + Dressing Kit", "Procedure Consumable", "CONSUMABLE", 1, "185.00", "0.00"),
        ("892200001", "Botulinum Type A 100U Vial (Aesthetic/Clinical)", "Botulinum Toxin", "S4", 1, "1950.00", "0.00"),
    ]
    for nc, pname, gname, sch, ps, sep, dfee in nappi_data:
        db.add(RefNappi(nappi_code=nc, product_name=pname, generic_name=gname, schedule=sch, pack_size=ps, sep_zar=Decimal(sep), dispensing_fee_zar=Decimal(dfee)))

    await db.flush()

    # ==========================================================================
    # 2. TWO TENANTS (SHOWCASING MULTI-PRACTICE / BILLING BUREAU ARCHITECTURE)
    # ==========================================================================
    tenant_main = Tenant(
        name="Ubuntu Care Medical Group (Pty) Ltd",
        slug="ubuntu-care-za",
        deployment_mode="INTEGRATED",
        subscription_tier="ENTERPRISE_INTELLIGENCE",
        settings={"currency": "ZAR", "timezone": "Africa/Johannesburg", "vat_rate": 0.15},
    )
    tenant_bureau = Tenant(
        name="Cape Peninsula Specialist Suites (Bureau Client)",
        slug="cape-peninsula-suites",
        deployment_mode="STANDALONE",
        subscription_tier="GROWTH",
        settings={"currency": "ZAR", "timezone": "Africa/Johannesburg", "vat_rate": 0.15},
    )
    db.add_all([tenant_main, tenant_bureau])
    await db.flush()

    # Enable all modules & specialty packs on main tenant
    for m in ERP_MODULES:
        db.add(TenantModule(tenant_id=tenant_main.id, module_key=m["key"], is_enabled=True))
        db.add(TenantModule(tenant_id=tenant_bureau.id, module_key=m["key"], is_enabled=(m["key"] in {"core_practice", "sa_billing_rcm", "revenue_intelligence", "standalone_ingestion"})))

    for pk in SPECIALTY_PACKS:
        db.add(TenantSpecialtyPack(tenant_id=tenant_main.id, pack_code=pk, is_enabled=True))
        db.add(TenantSpecialtyPack(tenant_id=tenant_bureau.id, pack_code=pk, is_enabled=(pk in {"specialist_consult", "surgery_anaesthetics"})))

    # Practices & Branches
    practice = Practice(
        tenant_id=tenant_main.id,
        legal_name="Ubuntu Care Medical Group (Pty) Ltd",
        trading_name="Ubuntu Care Multi-Disciplinary Medical Centres",
        bhf_pcns_number="0845129",
        bhf_discipline_code="014",
        vat_number="4720289145",
        is_vat_registered=True,
        dispensing_licence_no="GP-DISP-88412",
        default_switch_provider="SIMULATOR",
    )
    practice_cape = Practice(
        tenant_id=tenant_bureau.id,
        legal_name="Cape Peninsula Specialist Suites Inc.",
        trading_name="Cape Peninsula Specialist Suites",
        bhf_pcns_number="0912440",
        bhf_discipline_code="032",
        vat_number="4310198221",
        is_vat_registered=True,
        default_switch_provider="HEALTHBRIDGE",
    )
    db.add_all([practice, practice_cape])
    await db.flush()

    br_sandton = Branch(tenant_id=tenant_main.id, practice_id=practice.id, name="Sandton Flagship Medical Centre", city="Johannesburg", province="Gauteng", address="90 Rivonia Rd, Sandton, 2196", phone="011 555 0140", rooms_count=6)
    br_rosebank = Branch(tenant_id=tenant_main.id, practice_id=practice.id, name="Rosebank Dental & Optom Studio", city="Johannesburg", province="Gauteng", address="15 Cradock Ave, Rosebank, 2196", phone="011 555 0240", rooms_count=4)
    br_pretoria = Branch(tenant_id=tenant_main.id, practice_id=practice.id, name="Pretoria East Allied & Day Clinic", city="Pretoria", province="Gauteng", address="210 Lynnwood Rd, Pretoria, 0081", phone="012 555 0340", rooms_count=4)
    br_cape = Branch(tenant_id=tenant_bureau.id, practice_id=practice_cape.id, name="Claremont Specialist Suites", city="Cape Town", province="Western Cape", address="42 Main Rd, Claremont, 7708", phone="021 555 0910", rooms_count=3)
    db.add_all([br_sandton, br_rosebank, br_pretoria, br_cape])
    await db.flush()

    # Users (demo credentials clearly documented)
    owner_user = User(
        tenant_id=tenant_main.id,
        email="owner@ubuntucare.co.za",
        password_hash=hash_password("MedVantage2026!"),
        full_name="Dr Thabo Mokoena (Practice Owner)",
        role="BILLING_BUREAU_ADMIN",
    )
    manager_user = User(
        tenant_id=tenant_main.id,
        email="manager@ubuntucare.co.za",
        password_hash=hash_password("MedVantage2026!"),
        full_name="Naledi Dlamini (Practice Manager)",
        role="PRACTICE_MANAGER",
    )
    db.add_all([owner_user, manager_user])
    await db.flush()

    # 6 Multi-disciplinary SA Providers
    providers_list = [
        Provider(tenant_id=tenant_main.id, practice_id=practice.id, branch_id=br_sandton.id, user_id=owner_user.id, title="Dr", full_name="Thabo Mokoena", hpcsa_number="MP0784512", bhf_pcns_number="0845129", bhf_discipline_code="014", specialty_pack_code="gp_dispensing", default_slot_minutes=20, commission_rate_pct=Decimal("70.00"), commission_basis="COLLECTIONS", hpcsa_expiry=today + timedelta(days=210), indemnity_expiry=today + timedelta(days=95)),
        Provider(tenant_id=tenant_main.id, practice_id=practice.id, branch_id=br_sandton.id, title="Dr", full_name="Annelize van der Merwe", hpcsa_number="MP0612904", bhf_pcns_number="0845130", bhf_discipline_code="032", specialty_pack_code="specialist_consult", default_slot_minutes=30, commission_rate_pct=Decimal("68.00"), commission_basis="COLLECTIONS", hpcsa_expiry=today + timedelta(days=140), indemnity_expiry=today + timedelta(days=28)),
        Provider(tenant_id=tenant_main.id, practice_id=practice.id, branch_id=br_rosebank.id, title="Dr", full_name="Priya Naidoo", hpcsa_number="DP0442190", bhf_pcns_number="0548821", bhf_discipline_code="054", specialty_pack_code="dental_sada", default_slot_minutes=30, commission_rate_pct=Decimal("60.00"), commission_basis="COLLECTIONS", hpcsa_expiry=today + timedelta(days=190), indemnity_expiry=today + timedelta(days=180)),
        Provider(tenant_id=tenant_main.id, practice_id=practice.id, branch_id=br_rosebank.id, title="Mr", full_name="Ruan Botha", hpcsa_number="OP0331942", bhf_pcns_number="0704419", bhf_discipline_code="070", specialty_pack_code="optometry_saoa", default_slot_minutes=30, commission_rate_pct=Decimal("55.00"), commission_basis="BILLINGS", hpcsa_expiry=today + timedelta(days=300), indemnity_expiry=today + timedelta(days=250)),
        Provider(tenant_id=tenant_main.id, practice_id=practice.id, branch_id=br_pretoria.id, title="Ms", full_name="Lerato Khumalo", hpcsa_number="PT0559812", bhf_pcns_number="0729104", bhf_discipline_code="072", specialty_pack_code="allied_rehab", default_slot_minutes=45, commission_rate_pct=Decimal("62.00"), commission_basis="COLLECTIONS", hpcsa_expiry=today + timedelta(days=120), indemnity_expiry=today + timedelta(days=150)),
        Provider(tenant_id=tenant_main.id, practice_id=practice.id, branch_id=br_pretoria.id, title="Dr", full_name="Yusuf Patel", hpcsa_number="MP0590011", bhf_pcns_number="0107741", bhf_discipline_code="010", specialty_pack_code="surgery_anaesthetics", default_slot_minutes=60, commission_rate_pct=Decimal("72.00"), commission_basis="COLLECTIONS", hpcsa_expiry=today + timedelta(days=240), indemnity_expiry=today + timedelta(days=200)),
    ]
    prov_cape = Provider(tenant_id=tenant_bureau.id, practice_id=practice_cape.id, branch_id=br_cape.id, title="Dr", full_name="Claire Jacobs", hpcsa_number="MP0711820", bhf_pcns_number="0912440", bhf_discipline_code="032", specialty_pack_code="specialist_consult", default_slot_minutes=30, commission_rate_pct=Decimal("65.00"))
    db.add_all(providers_list + [prov_cape])
    await db.flush()

    # ==========================================================================
    # 3. SYNTHETIC SOUTH AFRICAN PATIENTS (VALID LUHN SA IDs — ZERO REAL PHI)
    # ==========================================================================
    sa_names = [
        ("Sipho", "Ndlovu", "M", 1984), ("Zanele", "Mahlangu", "F", 1991), ("Johan", "Pretorius", "M", 1976),
        ("Fatima", "Essop", "F", 1988), ("Kagiso", "Molefe", "M", 1995), ("Chantal", "du Plessis", "F", 1982),
        ("Bongani", "Zulu", "M", 1979), ("Amina", "Kajee", "F", 1993), ("Pieter", "Venter", "M", 1969),
        ("Nomvula", "Sithole", "F", 1986), ("Devon", "Pillay", "M", 1990), ("Mieke", "Fourie", "F", 1997),
        ("Tshepo", "Mokoena", "M", 1981), ("Lindiwe", "Nkosi", "F", 1974), ("Gareth", "Williams", "M", 1985),
        ("Nomsa", "Khumalo", "F", 1992), ("Willem", "Coetzee", "M", 1965), ("Kavitha", "Govender", "F", 1989),
        ("Mandla", "Dube", "M", 1978), ("Rene", "Jacobs", "F", 1994), ("Sibusiso", "Mthembu", "M", 1983),
        ("Elize", "Nel", "F", 1971), ("Imran", "Suleman", "M", 1987), ("Thandi", "Radebe", "F", 1996),
        ("Craig", "Thompson", "M", 1980), ("Palesa", "Tshabalala", "F", 1990), ("Andre", "Steyn", "M", 1973),
        ("Nadia", "Abrahams", "F", 1985), ("Vusi", "Cele", "M", 1991), ("Hannah", "van Wyk", "F", 2016),
    ]
    patients: list[Patient] = []
    patient_schemes: dict[str, tuple[str, str, str, str]] = {}
    for idx, (fn, ln, g, yr) in enumerate(sa_names, start=1):
        dob = date(yr, ((idx * 3) % 12) + 1, ((idx * 5) % 27) + 1)
        sa_id = generate_valid_sa_id(dob, g, True, 100 + idx * 7)
        acc_type = "MEDICAL_AID" if idx <= 24 else ("COIDA" if idx <= 26 else ("CORPORATE" if idx == 27 else "PRIVATE_CASH"))
        pat = Patient(
            tenant_id=tenant_main.id,
            file_number=f"UC-{10000 + idx}",
            id_type="SA_ID",
            id_number=sa_id,
            first_name=fn,
            last_name=ln,
            date_of_birth=dob,
            gender=g,
            phone_mobile=f"+27 82 {300 + idx:03d} {4100 + idx * 13:04d}",
            email=f"{fn.lower()}.{ln.lower().replace(' ', '')}@example.co.za",
            account_type=acc_type,
            guarantor_name=f"{fn} {ln}" if acc_type != "CORPORATE" else "Gauteng Logistics Corp (Pty) Ltd",
            employer_name="Gauteng Logistics Corp" if acc_type in {"COIDA", "CORPORATE"} else None,
            coida_claim_number=f"WCA-2026-{8800 + idx}" if acc_type == "COIDA" else None,
            allergies=["Penicillin"] if idx % 6 == 0 else (["Latex"] if idx % 11 == 0 else []),
            chronic_conditions=["Hypertension (I10)"] if idx % 5 == 0 else (["Type 2 Diabetes (E11.9)"] if idx % 7 == 0 else []),
            popia_consent_granted=True,
        )
        db.add(pat)
        patients.append(pat)
        if acc_type == "MEDICAL_AID":
            sc = schemes_data[(idx - 1) % len(schemes_data)]
            opt = sc[5][idx % len(sc[5])]
            mem_no = f"{sc[0]}{400000 + idx * 17}"
            dep = "00" if idx % 3 != 0 else "01"
            patient_schemes[pat.file_number] = (sc[0], sc[1], opt, mem_no)
    await db.flush()

    for pat in patients:
        if pat.file_number in patient_schemes:
            sc_code, sc_name, opt, mem = patient_schemes[pat.file_number]
            db.add(PatientMedicalAid(
                tenant_id=tenant_main.id, patient_id=pat.id,
                scheme_code=sc_code, scheme_name=sc_name, option_name=opt,
                membership_number=mem, dependant_code="00", main_member_name=f"{pat.first_name} {pat.last_name}",
                last_mbv_status="ACTIVE", last_mbv_checked_at=datetime.now(timezone.utc) - timedelta(days=2),
            ))

    # ==========================================================================
    # 4. INVENTORY, BATCHES (WITH NEAR-EXPIRY R5,000+ & SUPPLIER COMPARISONS)
    # ==========================================================================
    inv_items_specs = [
        ("SKU-AUG-1G", "600123400001", "708214001", "Augmentin 1g Tabs (10s)", "Dispensary Meds", "GSK", "Alpha Pharm", "UPD Direct", "134.00", "S4", "Dispensary", "148.50", "139.00", "218.00", 42, 15, 80, 4, True),
        ("SKU-FLU-26", "600123400002", "705112002", "Vaxigrip Tetra Flu Vaccine 0.5ml", "Vaccines", "Sanofi", "Biovac Dist", "Transpharm", "152.00", "S4", "Cold Chain Fridge 1", "165.00", "155.00", "245.00", 38, 20, 100, 6, True),
        ("SKU-DENT-Z350", "600123400003", "831004001", "3M Filtek Z350 Dental Composite Syringe", "Dental Consumables", "3M", "Wright Millners", "Dental Warehouse", "565.00", "CONSUMABLE", "Rosebank Dental Store", "620.00", "590.00", "750.00", 14, 10, 40, 3, False),
        ("SKU-LIGN-2", "600123400004", "840120001", "Lignocaine 2% Dental Cartridges (Box 50)", "Dental Consumables", "Adcock", "Dental Warehouse", "Wright Millners", "380.00", "S4", "Rosebank Dental Store", "420.00", "395.00", "520.00", 6, 10, 30, 5, False),
        ("SKU-SUT-30", "600123400005", "892100001", "Sterile Suture Pack 3-0 + Dressing Kit", "Procedure Kits", "Smith+Nephew", "Medhold SA", "Surgical SA", "168.00", "CONSUMABLE", "Sandton Procedure Rm", "185.00", "175.00", "290.00", 8, 15, 60, 7, False),
        ("SKU-BOT-100", "600123400006", "892200001", "Botulinum Type A 100U Vial", "Aesthetic & Clinic", "Allergan", "Aesthetic Dist SA", "Medisurge", "1820.00", "S4", "Pretoria Cold Chain", "1950.00", "1840.00", "2850.00", 7, 5, 20, 12, False),
        ("SKU-DORM-S5", "600123400007", "712345001", "Dormicum 5mg/5ml Ampoule (S5)", "Controlled Theatre", "Roche", "UPD Hospital", None, None, "S5", "Schedule Safe A", "64.00", "60.00", "115.00", 24, 10, 50, 9, True),
        ("SKU-MORP-S6", "600123400008", "712998001", "Morphine Sulphate 10mg/ml Ampoule (S6)", "Controlled Theatre", "Fresenius", "UPD Hospital", None, None, "S6", "Schedule Safe A", "48.00", "45.00", "95.00", 18, 10, 40, 14, True),
        ("SKU-ORTH-SPL", "600123400009", None, "Thermoplastic Wrist/Ankle Splint Kit", "Allied Rehab", "BSN Medical", "PhysioSupply ZA", "Medhold SA", "295.00", "CONSUMABLE", "Pretoria Rehab Store", "340.00", "325.00", "490.00", 22, 8, 30, 82, False),
    ]
    inv_items: dict[str, InventoryItem] = {}
    for sku, bc, nc, name, cat, brd, sup, alt_s, alt_p, sch, loc, cost, pcost, sell, qoh, mn, mx, idle, disp in inv_items_specs:
        it = InventoryItem(
            tenant_id=tenant_main.id,
            branch_id=br_rosebank.id if "Dental" in cat else (br_pretoria.id if "Allied" in cat or "Aesthetic" in cat else br_sandton.id),
            sku=sku, barcode=bc, nappi_code=nc, name=name, category=cat, brand=brd,
            supplier_name=sup, alt_supplier_name=alt_s, alt_supplier_price_zar=Decimal(alt_p) if alt_p else None,
            schedule=sch, storage_location=loc, unit_cost_zar=Decimal(cost), prev_unit_cost_zar=Decimal(pcost),
            selling_price_zar=Decimal(sell), quantity_on_hand=qoh, min_level=mn, max_level=mx,
            days_since_last_move=idle, is_dispensing_med=disp,
        )
        db.add(it)
        inv_items[sku] = it
    await db.flush()

    # Batches (include ~R6,400 expiring within 25-45 days + 1 expired batch for wastage KPI!)
    batches_specs = [
        ("SKU-FLU-26", "VAX-2026-A1", today + timedelta(days=28), 18, "165.00"),
        ("SKU-BOT-100", "BOT-2026-X4", today + timedelta(days=34), 2, "1950.00"),
        ("SKU-DENT-Z350", "FIL-2026-D9", today + timedelta(days=190), 14, "620.00"),
        ("SKU-AUG-1G", "AUG-2026-K2", today + timedelta(days=240), 42, "148.50"),
        ("SKU-SUT-30", "SUT-2025-OLD", today - timedelta(days=12), 5, "185.00"),
    ]
    for sku, bnum, exp, qty, ucost in batches_specs:
        db.add(StockBatch(tenant_id=tenant_main.id, item_id=inv_items[sku].id, batch_number=bnum, expiry_date=exp, quantity=qty, unit_cost_zar=Decimal(ucost)))

    db.add(StockMovement(tenant_id=tenant_main.id, item_id=inv_items["SKU-SUT-30"].id, movement_type="WASTAGE", quantity_delta=-4, unit_cost_zar=Decimal("185.00"), reference="EXP-WASTE-01"))

    # Procedure Consumable BOM links (for True Procedure Profitability!)
    bom_specs = [
        ("0206", "SKU-SUT-30", "1.5"),
        ("8341", "SKU-DENT-Z350", "0.5"),
        ("8341", "SKU-LIGN-2", "0.15"),
        ("8342", "SKU-DENT-Z350", "0.85"),
        ("58001", "SKU-BOT-100", "0.8"),
        ("58001", "SKU-SUT-30", "1.0"),
        ("72701", "SKU-ORTH-SPL", "0.3"),
    ]
    for t_code, sku, qty in bom_specs:
        db.add(ProcedureConsumable(tenant_id=tenant_main.id, tariff_code=t_code, item_id=inv_items[sku].id, qty_per_procedure=Decimal(qty)))

    # ==========================================================================
    # 5. APPOINTMENTS (90 DAYS) + TODAY'S WAITING ROOM + UNBILLED CONSULTS
    # ==========================================================================
    appt_types_by_pack = {
        "gp_dispensing": ("GP_CONSULT", "0190", "J06.9", Decimal("680.00"), Decimal("520.00"), Decimal("45.00"), "CONSULTATION"),
        "specialist_consult": ("SPECIALIST_CONSULT", "0190S", "I10", Decimal("1680.00"), Decimal("1150.00"), Decimal("85.00"), "SPECIALIST"),
        "dental_sada": ("DENTAL_RESTORATION", "8341", "K02.1", Decimal("1320.00"), Decimal("940.00"), Decimal("373.00"), "DENTAL"),
        "optometry_saoa": ("OPTOMETRY_EXAM", "11001", "H52.1", Decimal("750.00"), Decimal("580.00"), Decimal("60.00"), "OPTOMETRY"),
        "allied_rehab": ("PHYSIO_REHAB", "72701", "M54.5", Decimal("790.00"), Decimal("610.00"), Decimal("102.00"), "ALLIED_HEALTH"),
        "surgery_anaesthetics": ("THEATRE_ANAESTH", "58001", "S93.4", Decimal("3200.00"), Decimal("2400.00"), Decimal("1745.00"), "AESTHETICS_FACILITY"),
    }

    appointments: list[Appointment] = []
    # Create 95 historical appointments across past 85 days (with intentional low Friday afternoon utilisation!)
    for i in range(95):
        days_ago = rng.randint(1, 85)
        appt_day = today - timedelta(days=days_ago)
        if appt_day.weekday() >= 5:
            appt_day -= timedelta(days=appt_day.weekday() - 4)
        # Deliberately keep Friday afternoons sparse so Capacity & AI Auditor detect it authentically!
        if appt_day.weekday() == 4:
            hour = rng.choice([8, 9, 10, 11, 12, 15]) if rng.random() > 0.25 else 15
            if hour >= 14 and rng.random() < 0.72:
                hour = rng.choice([9, 10, 11])
        else:
            hour = rng.choice([8, 9, 10, 11, 12, 13, 14, 15, 16])

        prov = providers_list[i % len(providers_list)]
        pat = patients[i % len(patients)]
        atype, tcode, icd, priv_rate, sch_rate, cons_cost, rev_cat = appt_types_by_pack[prov.specialty_pack_code]
        start_dt = datetime(appt_day.year, appt_day.month, appt_day.day, hour, rng.choice([0, 15, 30]), tzinfo=timezone.utc)
        dur = prov.default_slot_minutes
        if i < 8:
            st = "NO_SHOW"
        elif i < 13:
            st = "CANCELLED"
        else:
            st = "COMPLETED"
        ap = Appointment(
            tenant_id=tenant_main.id, branch_id=prov.branch_id, provider_id=prov.id, patient_id=pat.id,
            room_name=f"Room {(i % 4) + 1}", appointment_type=atype, specialty_pack_code=prov.specialty_pack_code,
            start_at=start_dt, end_at=start_dt + timedelta(minutes=dur), duration_minutes=dur,
            actual_duration_minutes=dur + rng.randint(-3, 7) if st == "COMPLETED" else None,
            estimated_value_zar=priv_rate, status=st, reason=f"{atype.replace('_', ' ').title()}",
            reminder_sent=True, is_recall=(i % 6 == 0),
        )
        db.add(ap)
        appointments.append(ap)

    # Today's live Waiting Room appointments (for testing Kanban flow!)
    today_statuses = ["BOOKED", "CONFIRMED", "ARRIVED", "TRIAGE", "IN_CONSULT", "BILLING", "DEPARTED"]
    for idx, st in enumerate(today_statuses):
        prov = providers_list[idx % len(providers_list)]
        pat = patients[idx % len(patients)]
        atype, _, _, priv_rate, _, _, _ = appt_types_by_pack[prov.specialty_pack_code]
        start_dt = datetime(today.year, today.month, today.day, 8 + idx, 15, tzinfo=timezone.utc)
        db.add(Appointment(
            tenant_id=tenant_main.id, branch_id=prov.branch_id, provider_id=prov.id, patient_id=pat.id,
            room_name=f"Suite {idx + 1}", appointment_type=atype, specialty_pack_code=prov.specialty_pack_code,
            start_at=start_dt, end_at=start_dt + timedelta(minutes=prov.default_slot_minutes),
            duration_minutes=prov.default_slot_minutes, estimated_value_zar=priv_rate, status=st,
            reason=f"Today's {atype.replace('_', ' ').title()}", reminder_sent=True,
        ))
    await db.flush()

    # ==========================================================================
    # 6. SAMPLE CLINICAL ENCOUNTERS (SHOWCASING MULTI-NICHE SPECIALTY WIDGETS)
    # ==========================================================================
    db.add_all([
        ClinicalEncounter(
            tenant_id=tenant_main.id, branch_id=br_sandton.id, patient_id=patients[0].id, provider_id=providers_list[0].id,
            specialty_pack_code="gp_dispensing", encounter_date=today - timedelta(days=3),
            chief_complaint="Hypertension follow-up & persistent dry cough",
            subjective="BP controlled on home monitor; occasional evening cough for 5 days.",
            objective="Chest clear bilaterally, BP 132/84, HR 72, SpO2 98%.",
            assessment="Essential Hypertension (I10 — CDL/PMB) + Acute URTI (J06.9)",
            plan="Continue Amlodipine 5mg daily; supportive therapy; review in 3 months.",
            icd10_codes=["I10", "J06.9"],
            vitals={"bp_systolic": 132, "bp_diastolic": 84, "heart_rate": 72, "temp_c": 36.7, "spo2": 98, "weight_kg": 81},
            specialty_data={"cdl_status": "Registered PMB/CDL", "dispensed": True},
            prescriptions=[{"nappi_code": "708214001", "name": "Augmentin 1g Tabs", "dosage": "1 tab BD x 5 days", "schedule": "S4", "repeats": 0}],
            status="SIGNED", signed_at=datetime.now(timezone.utc) - timedelta(days=3),
        ),
        ClinicalEncounter(
            tenant_id=tenant_main.id, branch_id=br_rosebank.id, patient_id=patients[1].id, provider_id=providers_list[2].id,
            specialty_pack_code="dental_sada", encounter_date=today - timedelta(days=2),
            chief_complaint="Sensitivity upper right molar",
            subjective="Cold sensitivity on tooth 16 when drinking water.",
            objective="Occlusal-mesial dentine caries on FDI 16; vitality positive.",
            assessment="Dental caries of dentine (K02.1) — Tooth 16 OM",
            plan="Composite resin restoration (SADA 8342) on 16 OM under local anaesthetic.",
            icd10_codes=["K02.1"],
            vitals={"bp_systolic": 118, "bp_diastolic": 76, "heart_rate": 68},
            specialty_data={"odontogram": {"16": {"status": "RESTORED", "surfaces": ["O", "M"], "note": "Z350 Composite"}, "26": {"status": "CARIES", "surfaces": ["O"], "note": "Monitor"}, "36": {"status": "CROWN", "surfaces": ["ALL"], "note": "Existing Zirconia"}}},
            status="SIGNED", signed_at=datetime.now(timezone.utc) - timedelta(days=2),
        ),
        ClinicalEncounter(
            tenant_id=tenant_main.id, branch_id=br_rosebank.id, patient_id=patients[2].id, provider_id=providers_list[3].id,
            specialty_pack_code="optometry_saoa", encounter_date=today - timedelta(days=4),
            chief_complaint="Blurred distance vision while driving at night",
            subjective="Mild frontal headaches late afternoon.",
            objective="Fundi healthy, IOP 14mmHg OU.",
            assessment="Myopia (H52.1) & Astigmatism (H52.2)",
            plan="Prescribe single vision anti-reflective lenses (SAOA 11201).",
            icd10_codes=["H52.1", "H52.2"],
            specialty_data={"refraction": {"od_sph": "-1.75", "od_cyl": "-0.50", "od_axis": "90", "od_va": "6/6", "os_sph": "-1.50", "os_cyl": "-0.75", "os_axis": "85", "os_va": "6/6", "pd_mm": "63"}},
            status="DRAFT",
        ),
    ])

    # ==========================================================================
    # 7. INVOICES, EDI CLAIMS, PAYMENTS, BANK TXNS & INTENTIONAL LEAKAGE CASES
    # ==========================================================================
    completed_appts = [a for a in appointments if a.status == "COMPLETED"]
    # Leave 7 completed appointments deliberately UNBILLED (Rule 1!)
    billable_appts = completed_appts[7:]

    inv_seq = 1001
    created_invoices: list[Invoice] = []
    for idx, ap in enumerate(billable_appts):
        prov = next(p for p in providers_list if p.id == ap.provider_id)
        pat = next(p for p in patients if p.id == ap.patient_id)
        atype, tcode, icd, priv_rate, sch_rate, cons_cost, rev_cat = appt_types_by_pack[prov.specialty_pack_code]

        s_date = ap.start_at.date()
        # Make 3 older invoices approaching 120-day cutoff (Rule 9!)
        if idx in {5, 6, 7}:
            s_date = today - timedelta(days=106 + idx)
        # Make 2 invoices > 125 days expired or 185 days old debtor
        if idx == 8:
            s_date = today - timedelta(days=128)
        if idx == 9:
            s_date = today - timedelta(days=192)

        sub = priv_rate
        vat = zar(sub * Decimal("0.15"))
        tot = zar(sub + vat)
        sch_info = patient_schemes.get(pat.file_number)
        scheme_code = sch_info[0] if sch_info else None
        scheme_opt = sch_info[2] if sch_info else None

        if pat.account_type == "MEDICAL_AID" and scheme_code:
            sch_portion = zar(sch_rate * Decimal("1.15"))
            pat_portion = zar(max(Decimal("0.00"), tot - sch_portion))
        else:
            sch_portion = Decimal("0.00")
            pat_portion = tot

        inv_num = f"INV-2026-{inv_seq:04d}"
        inv_seq += 1

        # Determine scenario for rich, realistic Intelligence & Leakage analytics
        sch_paid = Decimal("0.00")
        pat_paid = Decimal("0.00")
        inv_status = "FINALIZED"
        write_off = Decimal("0.00")
        discount = Decimal("0.00")
        disc_auth = True

        if idx in {1, 2, 3}:
            # Rule 2: Invoiced Medical Aid NOT switched yet
            inv_status = "FINALIZED"
        elif idx == 4:
            # Rule 11: Unauthorised excessive discount/write-off
            discount = Decimal("620.00")
            disc_auth = False
            inv_status = "PAID"
            pat_paid = max(Decimal("0.00"), pat_portion - discount)
            sch_paid = sch_portion
        elif idx == 10:
            # Written off bad debt
            write_off = tot
            inv_status = "WRITTEN_OFF"
        elif pat.account_type == "MEDICAL_AID" and scheme_code:
            if idx in {11, 12, 13, 14, 15, 16}:
                # Rule 3: Rejected Medical Aid Claims
                inv_status = "REJECTED"
            elif idx in {17, 18, 19, 20}:
                # Rule 5: Scheme underpaid below expected scheme rate
                sch_paid = zar(sch_portion * Decimal("0.72"))
                inv_status = "PARTIAL"
            elif idx in {5, 6, 7, 8}:
                # Deadline approaching / expired
                inv_status = "REJECTED"
            elif idx in {21, 22, 23, 24}:
                # Paid by scheme, but Patient co-pay overdue (>30d) (Rule 7!)
                sch_paid = sch_portion
                pat_paid = Decimal("0.00")
                inv_status = "PARTIAL"
            else:
                # Healthy paid claim!
                sch_paid = sch_portion
                pat_paid = pat_portion
                inv_status = "PAID"
        else:
            if idx in {9, 25}:
                pat_paid = Decimal("0.00")
                inv_status = "FINALIZED"
            else:
                pat_paid = pat_portion
                inv_status = "PAID"

        inv = Invoice(
            tenant_id=tenant_main.id, practice_id=practice.id, branch_id=prov.branch_id,
            patient_id=pat.id, provider_id=prov.id, appointment_id=ap.id,
            invoice_number=inv_num, service_date=s_date, account_type=pat.account_type,
            scheme_code=scheme_code, scheme_option=scheme_opt,
            referring_pcns="0845129" if prov.bhf_discipline_code == "032" else None,
            pre_auth_number=f"AUTH-{5000 + idx}" if tcode == "58001" and idx % 2 == 0 else None,
            appointment_type=atype, revenue_category=rev_cat,
            subtotal_zar=sub, vat_total_zar=vat, discount_zar=discount, write_off_zar=write_off,
            total_zar=tot, scheme_portion_zar=sch_portion, patient_portion_zar=pat_portion,
            scheme_paid_zar=sch_paid, patient_paid_zar=pat_paid,
            direct_consumable_cost_zar=cons_cost, status=inv_status, discount_authorized=disc_auth,
        )
        db.add(inv)
        created_invoices.append(inv)
        await db.flush()

        # Add InvoiceLine (with 1 intentional missing external cause on idx==3 for Rule 8!)
        ext_code = "W19.9" if icd == "S93.4" and idx != 3 else None
        db.add(InvoiceLine(
            tenant_id=tenant_main.id, invoice_id=inv.id, line_number=1, line_type="TARIFF",
            tariff_code=tcode, description=f"{atype.replace('_', ' ').title()} ({tcode})",
            icd10_primary="S93.4" if idx == 3 else icd, external_cause_code=ext_code,
            is_pmb=(icd in {"I10", "E11.9", "J45.9", "F32.1"}),
            specialty_meta={"tooth": "16", "surfaces": ["O", "M"]} if tcode == "8341" else {},
            quantity=Decimal("1.00"), unit_price_zar=sub, expected_scheme_rate_zar=sch_rate,
            vat_zar=vat, line_total_zar=tot, scheme_amount_zar=sch_portion, patient_copay_zar=pat_portion,
            actual_scheme_paid_zar=sch_paid,
        ))

        # Create EDI Claims for switched Medical Aid invoices
        if pat.account_type == "MEDICAL_AID" and scheme_code and idx not in {1, 2, 3, 10}:
            rej_map = [
                ("21", "Invalid or missing external cause ICD-10-ZA code (V/W/X/Y required)", False),
                ("32", "Hospital/Facility pre-authorisation number missing or invalid", False),
                ("14", "Medical Savings Account exhausted — PMB motivation required for Risk Pool", True),
                ("02", "Dependant code mismatch on medical scheme profile", False),
            ]
            # Make GEMS & BONI slightly slower turnaround so Claims Intelligence & AI Auditor flag SLA breach!
            base_tat = 26 if scheme_code == "GEMS" else (19 if scheme_code == "BONI" else rng.randint(6, 13))
            if inv_status == "REJECTED":
                rc, rr, pmb_ex = rej_map[idx % len(rej_map)]
                cl_status = "REJECTED"
                appr = Decimal("0.00")
                tat = None
            elif inv_status == "PARTIAL" and sch_paid < sch_portion:
                rc, rr, pmb_ex = None, None, False
                cl_status = "PARTIAL"
                appr = sch_paid
                tat = base_tat
            else:
                rc, rr, pmb_ex = None, None, False
                cl_status = "PAID"
                appr = sch_paid
                tat = base_tat

            db.add(EdiClaim(
                tenant_id=tenant_main.id, invoice_id=inv.id, switch_provider="SIMULATOR",
                claim_mode="RTCC", switch_reference=f"SIM-{scheme_code}-{2026000 + idx}",
                scheme_code=scheme_code, scheme_option=scheme_opt or "",
                submitted_amount_zar=sch_portion, approved_amount_zar=appr, paid_amount_zar=sch_paid,
                patient_liability_zar=pat_portion, status=cl_status,
                rejection_code=rc, rejection_reason=rr, is_pmb_exception=pmb_ex,
                resubmission_count=1 if idx in {12, 14} else 0,
                pre_auth_number=inv.pre_auth_number,
                service_date=s_date, submission_deadline=s_date + timedelta(days=120),
                submitted_at=datetime(s_date.year, s_date.month, s_date.day, 15, 0, tzinfo=timezone.utc),
                paid_at=(datetime(s_date.year, s_date.month, s_date.day, 15, 0, tzinfo=timezone.utc) + timedelta(days=tat)) if tat else None,
                turnaround_days=tat,
            ))

        # Record Payments
        if sch_paid > 0:
            pay_dt = datetime(s_date.year, s_date.month, s_date.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=10)
            p_sch = Payment(
                tenant_id=tenant_main.id, invoice_id=inv.id, patient_id=pat.id,
                payer_type="MEDICAL_AID", method="ERA_EFT", amount_zar=sch_paid,
                reference=f"ERA-{scheme_code}-{inv_num}", is_allocated=True, bank_reconciled=True, received_at=pay_dt,
            )
            db.add(p_sch)
        if pat_paid > 0:
            p_method = rng.choice(["CARD", "EFT", "YOCO", "PAYFAST", "PAYSHAP", "CASH"])
            p_pat = Payment(
                tenant_id=tenant_main.id, invoice_id=inv.id, patient_id=pat.id,
                payer_type="PATIENT", method=p_method, amount_zar=pat_paid,
                reference=f"PAY-{inv_num}", is_allocated=True, bank_reconciled=True,
                received_at=datetime(s_date.year, s_date.month, s_date.day, 16, 0, tzinfo=timezone.utc),
            )
            db.add(p_pat)

    # Rule 12: 1 intentional Duplicate Invoice
    if created_invoices:
        ref_inv = created_invoices[26]
        dup = Invoice(
            tenant_id=tenant_main.id, practice_id=practice.id, branch_id=ref_inv.branch_id,
            patient_id=ref_inv.patient_id, provider_id=ref_inv.provider_id,
            invoice_number="INV-2026-DUP1", service_date=ref_inv.service_date,
            account_type=ref_inv.account_type, scheme_code=ref_inv.scheme_code,
            revenue_category=ref_inv.revenue_category, subtotal_zar=ref_inv.subtotal_zar,
            vat_total_zar=ref_inv.vat_total_zar, total_zar=ref_inv.total_zar,
            scheme_portion_zar=ref_inv.scheme_portion_zar, patient_portion_zar=ref_inv.patient_portion_zar,
            status="FINALIZED",
        )
        db.add(dup)

    # Rule 6: 2 Unallocated Receipts
    db.add_all([
        Payment(tenant_id=tenant_main.id, invoice_id=None, payer_type="PATIENT", method="EFT", amount_zar=Decimal("1450.00"), reference="FNB-EFT-UNKNOWN-882", is_allocated=False, bank_reconciled=False, received_at=datetime.now(timezone.utc) - timedelta(days=9)),
        Payment(tenant_id=tenant_main.id, invoice_id=None, payer_type="MEDICAL_AID", method="ERA_EFT", amount_zar=Decimal("3280.00"), reference="MEDSCHEME-BATCH-UNMATCHED", is_allocated=False, bank_reconciled=False, received_at=datetime.now(timezone.utc) - timedelta(days=6)),
    ])

    # Rule 10: Bank Transactions (matched + discrepancies)
    db.add_all([
        BankTransaction(tenant_id=tenant_main.id, txn_date=today - timedelta(days=4), description="DISCOVERY HEALTH ERA EFT 8821", reference="ERA-DH-8821", amount_zar=Decimal("24850.00"), reconciliation_status="MATCHED"),
        BankTransaction(tenant_main.id, txn_date=today - timedelta(days=7), description="YOCO MERCHANT SETTLEMENT", reference="YOCO-9941", amount_zar=Decimal("8920.00"), reconciliation_status="MATCHED") if False else BankTransaction(tenant_id=tenant_main.id, txn_date=today - timedelta(days=7), description="YOCO MERCHANT SETTLEMENT", reference="YOCO-9941", amount_zar=Decimal("8920.00"), reconciliation_status="MATCHED"),
        BankTransaction(tenant_id=tenant_main.id, txn_date=today - timedelta(days=5), description="GEMS REMITTANCE SHORT DEPOSIT", reference="GEMS-REM-4012", amount_zar=Decimal("2940.00"), reconciliation_status="DISCREPANCY"),
        BankTransaction(tenant_id=tenant_main.id, txn_date=today - timedelta(days=3), description="DIRECT EFT PATIENT DEPOSIT NO REF", reference="ABSA-772019", amount_zar=Decimal("1650.00"), reconciliation_status="UNALLOCATED"),
    ])

    # Debtor Followups
    if len(created_invoices) > 22:
        db.add(DebtorFollowup(
            tenant_id=tenant_main.id, invoice_id=created_invoices[21].id, patient_id=created_invoices[21].patient_id,
            assigned_staff="Thandi (Collections)", action_type="ARRANGEMENT", channel="WHATSAPP",
            status="PROMISE_TO_PAY", arrangement_monthly_zar=Decimal("450.00"),
            payment_link_url=f"https://pay.medvantage.co.za/za/{created_invoices[21].invoice_number}",
            next_followup_date=today + timedelta(days=5), notes="Patient agreed to R450/month PayShap arrangement.",
        ))

    # ==========================================================================
    # 8. OPERATING EXPENSES & MONTHLY BUDGETS (LAST 3 MONTHS)
    # ==========================================================================
    for m_back in range(3):
        m_date = (today.replace(day=1) - timedelta(days=28 * m_back)).replace(day=15)
        mk = m_date.strftime("%Y-%m")
        db.add_all([
            OperatingExpense(tenant_id=tenant_main.id, branch_id=br_sandton.id, expense_date=m_date, category="SALARIES", description="Clinical Nursing, Reception & Admin Payroll", vendor="PaySpace ZA", amount_zar=Decimal("18500.00"), is_paid=True, is_fixed=True),
            OperatingExpense(tenant_id=tenant_main.id, branch_id=br_sandton.id, expense_date=m_date, category="RENT_UTILITIES", description="Sandton, Rosebank & Pretoria Suites Lease + Eskom/Solar", vendor="Growthpoint Properties", amount_zar=Decimal("11200.00"), is_paid=True, is_fixed=True),
            OperatingExpense(tenant_id=tenant_main.id, branch_id=br_rosebank.id, expense_date=m_date, category="EQUIPMENT_MAINT", description="Dental Chairs, Autoclave & OCT Servicing SLA", vendor="MedTech Service ZA", amount_zar=Decimal("3100.00"), is_paid=True, is_fixed=True),
            OperatingExpense(tenant_id=tenant_main.id, branch_id=br_pretoria.id, expense_date=m_date, category="ADMIN_BILLING", description="EDI Switching Fees, Malpractice & Fibre", vendor="Switch & Indemnity", amount_zar=Decimal("2650.00"), is_paid=(m_back > 0), is_fixed=True),
            OperatingExpense(tenant_id=tenant_main.id, branch_id=br_sandton.id, expense_date=m_date, category="CONSUMABLES", description="General Clinic Restock & PPE", vendor="Medhold SA", amount_zar=Decimal("2400.00"), is_paid=True, is_fixed=False),
            BudgetTarget(tenant_id=tenant_main.id, month_key=mk, revenue_budget_zar=Decimal("52000.00"), opex_budget_zar=Decimal("36500.00"), net_profit_budget_zar=Decimal("12500.00")),
        ])

    # Saved Custom Report Templates
    db.add_all([
        SavedReport(tenant_id=tenant_main.id, name="Revenue & Collection by Medical Scheme", description="Compare billed, collected, and outstanding ZAR per SA medical scheme.", config={"dataset": "billing", "dimension": "scheme_code", "chart_type": "BAR"}),
        SavedReport(tenant_id=tenant_main.id, name="Practitioner Production & Gross Profit", description="Monthly practitioner billing vs direct consumable gross profit.", config={"dataset": "billing", "dimension": "provider", "chart_type": "BAR"}),
        SavedReport(tenant_id=tenant_main.id, name="Monthly Revenue Trend", description="Month-by-month billed vs collected revenue trend.", config={"dataset": "billing", "dimension": "month", "chart_type": "LINE"}),
        SavedReport(tenant_id=tenant_main.id, name="Operating Expenditure Breakdown", description="OpEx categories for practice profitability review.", config={"dataset": "expenses", "dimension": "category", "chart_type": "BAR"}),
    ])

    # POPIA Audit Log Starter Entries
    db.add_all([
        AuditLog(tenant_id=tenant_main.id, actor_user_id=owner_user.id, action="SYSTEM_SEED_SYNTHETIC_DATA", resource_type="TENANT", resource_id=tenant_main.id, details={"popia_note": "100% synthetic SA demo data generated."}),
        AuditLog(tenant_id=tenant_main.id, actor_user_id=owner_user.id, action="CLINICAL_ENCOUNTER_SIGNED", resource_type="CLINICAL_ENCOUNTER", resource_id="initial", details={"hpcsa_booklet_9": "Append-only lock applied."}),
    ])

    await db.flush()

    # Run the 12-Rule Deterministic Leakage Audit immediately so dashboard opens populated!
    await run_leakage_audit(db, tenant_main.id)
    await db.commit()
