"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, FileText, Lock, Plus, Search, ShieldCheck, Stethoscope, Zap } from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

const FDI_TEETH = [
  "18","17","16","15","14","13","12","11","21","22","23","24","25","26","27","28",
  "48","47","46","45","44","43","42","41","31","32","33","34","35","36","37","38",
];

export default function PatientsEmrBillingView({ context, initialSub }: { context: any; initialSub?: "PATIENTS" | "EMR" | "BILLING" }) {
  const [sub, setSub] = useState<"PATIENTS" | "EMR" | "BILLING">(initialSub || "PATIENTS");
  const [patients, setPatients] = useState<any[]>([]);
  const [encounters, setEncounters] = useState<any[]>([]);
  const [refData, setRefData] = useState<any>(null);
  const [search, setSearch] = useState("");
  const [toast, setToast] = useState("");

  // New Patient Form + live SA ID validation
  const [patForm, setPatForm] = useState({
    id_number: "", first_name: "", last_name: "", phone_mobile: "+27 82 ",
    account_type: "MEDICAL_AID", scheme_code: "DISC", option_name: "Saver", membership_number: "",
  });
  const [idCheck, setIdCheck] = useState<any>(null);

  // Modular EMR Specialty Widget Form
  const [emrPack, setEmrPack] = useState("dental_sada");
  const [emrPatientId, setEmrPatientId] = useState("");
  const [chiefComplaint, setChiefComplaint] = useState("Posterior tooth sensitivity / assessment");
  const [soapPlan, setSoapPlan] = useState("Composite restoration & follow-up in 2 weeks.");
  const [odontogram, setOdontogram] = useState<Record<string, string>>({ "16": "CARIES", "36": "CROWN" });
  const [refraction, setRefraction] = useState({ od_sph: "-1.50", od_cyl: "-0.50", od_axis: "90", os_sph: "-1.25", os_cyl: "-0.25", os_axis: "85", pd_mm: "62" });

  // SA Claim Scrubber & Billing Form
  const [billPatId, setBillPatId] = useState("");
  const [billProvId, setBillProvId] = useState("");
  const [billScheme, setBillScheme] = useState("DISC");
  const [billTariff, setBillTariff] = useState("0190");
  const [billIcd, setBillIcd] = useState("S93.4");
  const [billExtCause, setBillExtCause] = useState("");
  const [billModifier, setBillModifier] = useState("");
  const [billTooth, setBillTooth] = useState("");
  const [scrubRes, setScrubRes] = useState<any>(null);
  const [rtccRes, setRtccRes] = useState<any>(null);

  async function load() {
    const [p, e, r] = await Promise.all([
      apiFetch(`/patients${search ? `?q=${encodeURIComponent(search)}` : ""}`),
      apiFetch("/encounters"),
      apiFetch("/reference/all"),
    ]);
    setPatients(p);
    setEncounters(e);
    setRefData(r);
    if (!emrPatientId && p[0]) setEmrPatientId(p[0].id);
    if (!billPatId && p[0]) setBillPatId(p[0].id);
    if (!billProvId && context?.providers?.[0]) setBillProvId(context.providers[0].id);
  }

  useEffect(() => {
    load();
  }, [search]);

  useEffect(() => {
    if (initialSub) setSub(initialSub);
  }, [initialSub]);

  async function checkSaId(val: string) {
    setPatForm({ ...patForm, id_number: val });
    if (val.replace(/\s+/g, "").length === 13) {
      const res = await apiFetch(`/reference/validate-sa-id?id_number=${encodeURIComponent(val)}`);
      setIdCheck(res);
    } else {
      setIdCheck(null);
    }
  }

  async function createPatient(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiFetch("/patients", {
        method: "POST",
        body: JSON.stringify({ ...patForm, id_type: "SA_ID" }),
      });
      setToast(`Patient registered (${res.file_number}) · Auto-parsed DOB: ${res.date_of_birth}, Gender: ${res.gender}`);
      setPatForm({ ...patForm, id_number: "", first_name: "", last_name: "", membership_number: "" });
      setIdCheck(null);
      await load();
    } catch (err: any) {
      setToast(`Validation error: ${err.message}`);
    }
  }

  async function createEncounter(e: React.FormEvent) {
    e.preventDefault();
    const prov = context?.providers?.[0];
    const br = context?.branches?.[0];
    const specData = emrPack === "dental_sada" ? { odontogram } : emrPack === "optometry_saoa" ? { refraction } : { chronic_review: true };
    const res = await apiFetch("/encounters", {
      method: "POST",
      body: JSON.stringify({
        patient_id: emrPatientId, provider_id: prov.id, branch_id: br.id,
        specialty_pack_code: emrPack, chief_complaint: chiefComplaint,
        subjective: chiefComplaint, assessment: "Structured clinical assessment recorded",
        plan: soapPlan, icd10_codes: emrPack === "dental_sada" ? ["K02.1"] : ["I10"],
        specialty_data: specData,
      }),
    });
    setToast(`Clinical encounter created (${res.id.slice(0, 8)} · DRAFT)`);
    await load();
  }

  async function signEncounter(id: string) {
    await apiFetch(`/encounters/${id}/sign`, { method: "POST" });
    setToast("Encounter cryptographically signed & locked (HPCSA Booklet 9 append-only).");
    await load();
  }

  async function runScrub(createAndSwitch = false) {
    setRtccRes(null);
    const br = context?.branches?.[0];
    const payload = {
      patient_id: billPatId,
      provider_id: billProvId || context?.providers?.[0]?.id,
      branch_id: br?.id,
      account_type: billScheme === "PRIVATE" ? "PRIVATE_CASH" : "MEDICAL_AID",
      scheme_code: billScheme === "PRIVATE" ? null : billScheme,
      lines: [
        {
          tariff_code: billTariff,
          icd10_primary: billIcd,
          external_cause_code: billExtCause || null,
          modifiers: billModifier ? [billModifier] : [],
          specialty_meta: billTooth ? { tooth: billTooth, surfaces: ["O", "M"] } : {},
          quantity: 1,
        },
      ],
      auto_switch_rtcc: createAndSwitch,
    };
    try {
      if (createAndSwitch) {
        const res = await apiFetch("/billing/invoices", { method: "POST", body: JSON.stringify(payload) });
        setScrubRes(res.scrub);
        setRtccRes(res.rtcc);
        setToast(`SARS Tax Invoice ${res.invoice_number} finalized & switched!`);
      } else {
        const res = await apiFetch("/billing/scrub", { method: "POST", body: JSON.stringify(payload) });
        setScrubRes(res);
      }
    } catch (err: any) {
      setToast(`Claim Scrubber Blocked: ${err.message}`);
    }
  }

  function cycleTooth(t: string) {
    const states = ["", "CARIES", "RESTORED", "CROWN", "MISSING"];
    const curr = odontogram[t] || "";
    const next = states[(states.indexOf(curr) + 1) % states.length];
    const copy = { ...odontogram };
    if (!next) delete copy[t];
    else copy[t] = next;
    setOdontogram(copy);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            SA Practice Management Core: MPI, Modular EMR & Billing Scrubber
          </h1>
          <p className="text-sm text-slate-500">
            South African 13-digit ID validation, HPCSA Booklet 9 append-only specialty EMR & live CMS ICD-10-ZA scrubber.
          </p>
        </div>
        <div className="flex rounded-lg border bg-white p-1">
          {(["PATIENTS", "EMR", "BILLING"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setSub(t)}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold ${sub === t ? "bg-slate-900 text-white" : "text-slate-600"}`}
            >
              {t === "PATIENTS" ? "Patients (MPI)" : t === "EMR" ? "Modular Clinical EMR" : "SA Billing & Scrubber"}
            </button>
          ))}
        </div>
      </div>

      {toast && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {toast}
        </div>
      )}

      {sub === "PATIENTS" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900">Patient Master Index ({patients.length})</h2>
              <div className="relative">
                <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search name, SA ID, file #..."
                  className="rounded-lg border py-1.5 pl-8 pr-3 text-xs"
                />
              </div>
            </div>
            <div className="max-h-[460px] overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 border-b bg-slate-50 text-slate-500">
                  <tr>
                    <th className="py-2 px-2">File #</th>
                    <th className="py-2 px-2">Patient & SA ID</th>
                    <th className="py-2 px-2">DOB / Sex</th>
                    <th className="py-2 px-2">Medical Aid / Account</th>
                    <th className="py-2 px-2">Clinical Alerts</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {patients.map((p) => (
                    <tr key={p.id} className="hover:bg-slate-50">
                      <td className="py-2 px-2 font-mono font-semibold text-slate-700">{p.file_number}</td>
                      <td className="py-2 px-2">
                        <div className="font-semibold text-slate-900">{p.first_name} {p.last_name}</div>
                        <div className="font-mono text-[10px] text-slate-500">{p.id_number}</div>
                      </td>
                      <td className="py-2 px-2">{p.date_of_birth} ({p.gender})</td>
                      <td className="py-2 px-2">
                        {p.medical_aid ? (
                          <div>
                            <span className="font-semibold text-blue-800">{p.medical_aid.scheme_code}</span>{" "}
                            <span className="text-slate-600">{p.medical_aid.option_name}</span>
                            <div className="font-mono text-[10px] text-slate-500">{p.medical_aid.membership_number} (Dep {p.medical_aid.dependant_code})</div>
                          </div>
                        ) : (
                          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">{p.account_type}</span>
                        )}
                      </td>
                      <td className="py-2 px-2">
                        {(p.allergies || []).map((a: string) => (
                          <span key={a} className="mr-1 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-700">Allergy: {a}</span>
                        ))}
                        {(p.chronic_conditions || []).map((c: string) => (
                          <span key={c} className="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-semibold text-purple-800">{c}</span>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-2 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Plus className="h-4 w-4 text-emerald-600" /> Register SA Patient (Live Luhn ID Check)
            </h2>
            <form onSubmit={createPatient} className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-600">SA 13-Digit ID Number</label>
                <input
                  required
                  value={patForm.id_number}
                  onChange={(e) => checkSaId(e.target.value)}
                  placeholder="e.g. 9001015009087"
                  className="mt-1 w-full rounded-lg border px-2.5 py-1.5 font-mono"
                />
                {idCheck && (
                  <div className={`mt-1 rounded p-1.5 text-[11px] ${idCheck.valid ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-700"}`}>
                    {idCheck.valid
                      ? `Valid SA ID · DOB: ${idCheck.date_of_birth} · ${idCheck.gender} · ${idCheck.citizenship}`
                      : idCheck.error}
                  </div>
                )}
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="First Name" value={patForm.first_name} onChange={(e) => setPatForm({ ...patForm, first_name: e.target.value })} className="rounded-lg border px-2.5 py-1.5" />
                <input required placeholder="Surname" value={patForm.last_name} onChange={(e) => setPatForm({ ...patForm, last_name: e.target.value })} className="rounded-lg border px-2.5 py-1.5" />
              </div>
              <input placeholder="Mobile (+27...)" value={patForm.phone_mobile} onChange={(e) => setPatForm({ ...patForm, phone_mobile: e.target.value })} className="w-full rounded-lg border px-2.5 py-1.5" />
              <div className="grid grid-cols-2 gap-2">
                <select value={patForm.scheme_code} onChange={(e) => setPatForm({ ...patForm, scheme_code: e.target.value })} className="rounded-lg border px-2.5 py-1.5">
                  <option value="DISC">Discovery Health</option>
                  <option value="BONI">Bonitas</option>
                  <option value="GEMS">GEMS</option>
                  <option value="MOME">Momentum</option>
                </select>
                <input placeholder="Membership No" value={patForm.membership_number} onChange={(e) => setPatForm({ ...patForm, membership_number: e.target.value })} className="rounded-lg border px-2.5 py-1.5 font-mono" />
              </div>
              <button type="submit" className="w-full rounded-lg bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-700">
                Register Patient (POPIA Consent Logged)
              </button>
            </form>
          </div>
        </div>
      )}

      {sub === "EMR" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Stethoscope className="h-4 w-4 text-emerald-600" /> Modular Specialty Encounter Builder
            </h2>
            <form onSubmit={createEncounter} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="font-semibold text-slate-600">Patient</label>
                  <select value={emrPatientId} onChange={(e) => setEmrPatientId(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5">
                    {patients.slice(0, 15).map((p) => (
                      <option key={p.id} value={p.id}>{p.first_name} {p.last_name} ({p.file_number})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-600">Active Specialty Pack Widget</label>
                  <select value={emrPack} onChange={(e) => setEmrPack(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5">
                    <option value="dental_sada">Dental Studio — Interactive FDI Odontogram</option>
                    <option value="optometry_saoa">Optometry — OD/OS Refraction Grid</option>
                    <option value="gp_dispensing">GP Primary & Dispensing SOAP</option>
                  </select>
                </div>
              </div>

              {emrPack === "dental_sada" && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="mb-2 flex items-center justify-between text-[11px] font-bold text-slate-700">
                    <span>Interactive FDI Odontogram (Click any tooth to mark Caries / Restored / Crown / Missing)</span>
                  </div>
                  <div className="grid grid-cols-8 gap-1 sm:grid-cols-16">
                    {FDI_TEETH.map((t) => {
                      const st = odontogram[t];
                      const cls =
                        st === "CARIES" ? "bg-rose-500 text-white" :
                        st === "RESTORED" ? "bg-blue-500 text-white" :
                        st === "CROWN" ? "bg-amber-500 text-white" :
                        st === "MISSING" ? "bg-slate-800 text-white line-through" :
                        "bg-white text-slate-700 border-slate-300";
                      return (
                        <button type="button" key={t} onClick={() => cycleTooth(t)} className={`rounded border py-1.5 font-mono text-[10px] font-bold ${cls}`}>
                          {t}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {emrPack === "optometry_saoa" && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="mb-2 text-[11px] font-bold text-slate-700">Optometric Refraction (OD / OS)</div>
                  <div className="grid grid-cols-3 gap-2">
                    <input value={refraction.od_sph} onChange={(e) => setRefraction({ ...refraction, od_sph: e.target.value })} placeholder="OD Sph" className="rounded border bg-white px-2 py-1 font-mono" />
                    <input value={refraction.od_cyl} onChange={(e) => setRefraction({ ...refraction, od_cyl: e.target.value })} placeholder="OD Cyl" className="rounded border bg-white px-2 py-1 font-mono" />
                    <input value={refraction.od_axis} onChange={(e) => setRefraction({ ...refraction, od_axis: e.target.value })} placeholder="OD Axis" className="rounded border bg-white px-2 py-1 font-mono" />
                    <input value={refraction.os_sph} onChange={(e) => setRefraction({ ...refraction, os_sph: e.target.value })} placeholder="OS Sph" className="rounded border bg-white px-2 py-1 font-mono" />
                    <input value={refraction.os_cyl} onChange={(e) => setRefraction({ ...refraction, os_cyl: e.target.value })} placeholder="OS Cyl" className="rounded border bg-white px-2 py-1 font-mono" />
                    <input value={refraction.os_axis} onChange={(e) => setRefraction({ ...refraction, os_axis: e.target.value })} placeholder="OS Axis" className="rounded border bg-white px-2 py-1 font-mono" />
                  </div>
                </div>
              )}

              <input value={chiefComplaint} onChange={(e) => setChiefComplaint(e.target.value)} placeholder="Chief Complaint" className="w-full rounded-lg border px-2.5 py-1.5" />
              <textarea rows={2} value={soapPlan} onChange={(e) => setSoapPlan(e.target.value)} placeholder="Clinical Plan / e-Script" className="w-full rounded-lg border px-2.5 py-1.5" />
              <button type="submit" className="w-full rounded-lg bg-slate-900 py-2 font-semibold text-white hover:bg-slate-800">
                Save Clinical Encounter (Draft)
              </button>
            </form>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <FileText className="h-4 w-4 text-slate-700" /> Clinical Timeline (HPCSA Booklet 9 Append-Only)
            </h2>
            <div className="max-h-[460px] space-y-3 overflow-y-auto">
              {encounters.map((enc) => (
                <div key={enc.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">{enc.patient_name} · {enc.provider_name}</span>
                    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${enc.status === "SIGNED" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                      {enc.status === "SIGNED" && <Lock className="h-2.5 w-2.5" />} {enc.status}
                    </span>
                  </div>
                  <div className="mt-1 font-mono text-[10px] text-slate-500">
                    Pack: {enc.specialty_pack_code} · ICD-10-ZA: {(enc.icd10_codes || []).join(", ")} · {enc.encounter_date}
                  </div>
                  <p className="mt-1.5 text-slate-700"><strong>Complaint:</strong> {enc.chief_complaint}</p>
                  <p className="mt-0.5 text-slate-600"><strong>Plan:</strong> {enc.plan}</p>
                  {enc.status === "DRAFT" && (
                    <button onClick={() => signEncounter(enc.id)} className="mt-2 inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700">
                      <ShieldCheck className="h-3 w-3" /> Sign & Lock Record (HPCSA)
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {sub === "BILLING" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-2 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Zap className="h-4 w-4 text-emerald-600" /> Interactive SA Claim Scrubber & RTCC Switch Builder
            </h2>
            <p className="mb-3 text-xs text-slate-500">
              Try scrubbing <code className="font-mono">S93.4</code> without an external cause code to see CMS blocking, then add <code className="font-mono">W19.9</code> + modifier <code className="font-mono">0011</code> (After-Hours +50%) and finalize via RTCC!
            </p>
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="font-semibold text-slate-600">Patient</label>
                  <select value={billPatId} onChange={(e) => setBillPatId(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5">
                    {patients.slice(0, 15).map((p) => <option key={p.id} value={p.id}>{p.first_name} {p.last_name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-600">Medical Scheme / Account</label>
                  <select value={billScheme} onChange={(e) => setBillScheme(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5">
                    <option value="DISC">Discovery Health (DISC)</option>
                    <option value="BONI">Bonitas (BONI)</option>
                    <option value="GEMS">GEMS</option>
                    <option value="PRIVATE">Private / Cash</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="font-semibold text-slate-600">SA Procedure Tariff</label>
                  <select value={billTariff} onChange={(e) => setBillTariff(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5">
                    {(refData?.tariffs || []).map((t: any) => (
                      <option key={t.tariff_code} value={t.tariff_code}>
                        [{t.schedule}] {t.tariff_code} — {t.description.slice(0, 32)}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-600">SA Modifier</label>
                  <select value={billModifier} onChange={(e) => setBillModifier(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5">
                    <option value="">None</option>
                    <option value="0011">0011 — After-Hours / Emergency (+50%)</option>
                    <option value="0005">0005 — Multiple Procedures Cascade</option>
                    <option value="0036">0036 — Anaesthetic High-Risk BMI/ASA (+50%)</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="font-semibold text-slate-600">Primary ICD-10-ZA</label>
                  <select value={billIcd} onChange={(e) => setBillIcd(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5 font-mono">
                    {(refData?.icd10_za || []).filter((i: any) => !i.is_external_cause).map((i: any) => (
                      <option key={i.code} value={i.code}>{i.code} {i.is_pmb ? "(PMB)" : ""} — {i.description.slice(0, 22)}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-600">External Cause (V/W/X/Y)</label>
                  <select value={billExtCause} onChange={(e) => setBillExtCause(e.target.value)} className="mt-1 w-full rounded-lg border px-2 py-1.5 font-mono">
                    <option value="">None</option>
                    <option value="W19.9">W19.9 — Fall</option>
                    <option value="W25.9">W25.9 — Sharp Glass</option>
                    <option value="V89.2">V89.2 — Motor Vehicle</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-600">FDI Tooth (Dental)</label>
                  <input value={billTooth} onChange={(e) => setBillTooth(e.target.value)} placeholder="e.g. 16" className="mt-1 w-full rounded-lg border px-2 py-1.5 font-mono" />
                </div>
              </div>
              <div className="flex gap-2 pt-2">
                <button type="button" onClick={() => runScrub(false)} className="flex-1 rounded-lg border border-slate-300 bg-white py-2 font-semibold text-slate-800 hover:bg-slate-50">
                  1. Run SA Claim Scrubber
                </button>
                <button type="button" onClick={() => runScrub(true)} className="flex-1 rounded-lg bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-700">
                  2. Finalize Invoice & Switch RTCC
                </button>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-bold text-slate-900">Live Scrubber, Dual-Ledger & RTCC Output</h2>
            {!scrubRes ? (
              <p className="text-xs text-slate-500">Click "Run SA Claim Scrubber" to validate coding & compute ZAR dual-ledger splits.</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className={`rounded-lg p-3 font-semibold ${scrubRes.valid ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"}`}>
                  {scrubRes.valid ? "✓ Passed CMS / ICD-10-ZA / BHF Pre-Submission Scrub" : "✕ Blocked by SA Claim Scrubber"}
                  {scrubRes.pmb_detected && <span className="ml-2 rounded bg-purple-600 px-2 py-0.5 text-[10px] text-white">PMB ELIGIBLE</span>}
                </div>
                {(scrubRes.errors || []).map((e: any, i: number) => (
                  <div key={i} className="rounded border border-rose-200 bg-rose-50 p-2 text-rose-800">
                    <strong>[{e.code}]</strong> {e.message}
                  </div>
                ))}
                {(scrubRes.warnings || []).map((w: any, i: number) => (
                  <div key={i} className="rounded border border-amber-200 bg-amber-50 p-2 text-amber-800">
                    <strong>[{w.code}]</strong> {w.message}
                  </div>
                ))}
                <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 font-mono">
                  <div>Subtotal (Excl VAT): <strong>{formatZAR(scrubRes.subtotal_zar)}</strong></div>
                  <div>SA VAT (15%): <strong>{formatZAR(scrubRes.vat_total_zar)}</strong></div>
                  <div>Total SARS Invoice: <strong>{formatZAR(scrubRes.total_zar)}</strong></div>
                  <div className="text-blue-700">Medical Aid Portion: <strong>{formatZAR(scrubRes.scheme_portion_zar)}</strong></div>
                  <div className="text-amber-800 col-span-2">Patient Co-Payment / Private Excess: <strong>{formatZAR(scrubRes.patient_portion_zar)}</strong></div>
                </div>
                {rtccRes && (
                  <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3">
                    <div className="flex items-center gap-1.5 font-bold text-emerald-900">
                      <CheckCircle2 className="h-4 w-4" /> Real-Time Switch Response ({rtccRes.provider}) — {rtccRes.status}
                    </div>
                    <div className="mt-1 text-emerald-800">{rtccRes.message}</div>
                    <div className="mt-1 font-mono text-[11px] text-emerald-700">Ref: {rtccRes.switch_reference}</div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
