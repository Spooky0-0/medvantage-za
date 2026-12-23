"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Bot,
  Boxes,
  Building2,
  CalendarClock,
  FileBarChart2,
  FileSpreadsheet,
  HeartPulse,
  Landmark,
  Layers,
  Radio,
  Receipt,
  ShieldAlert,
  Stethoscope,
  Upload,
  Users,
} from "lucide-react";
import { apiFetch, setActiveTenantId } from "@/lib/api";
import ExecutiveView from "@/components/views/ExecutiveView";
import AiAuditorView from "@/components/views/AiAuditorView";
import LeakageView from "@/components/views/LeakageView";
import ClaimsSwitchView from "@/components/views/ClaimsSwitchView";
import DebtorsView from "@/components/views/DebtorsView";
import CapacityDiaryView from "@/components/views/CapacityDiaryView";
import PatientsEmrBillingView from "@/components/views/PatientsEmrBillingView";
import InventoryProfitView from "@/components/views/InventoryProfitView";
import ReportsImportPackageView from "@/components/views/ReportsImportPackageView";

const NAV_GROUPS = [
  {
    heading: "Practice Intelligence & Revenue",
    items: [
      { id: "executive", label: "Executive Dashboard", icon: BarChart3 },
      { id: "ai-auditor", label: "AI Practice Auditor", icon: Bot },
      { id: "leakage", label: "Revenue Leakage (12 Rules)", icon: ShieldAlert },
      { id: "claims", label: "Claims & EDI Switching", icon: Radio },
      { id: "debtors", label: "Debtors (0–180+d)", icon: Landmark },
      { id: "capacity", label: "Diary & Capacity", icon: CalendarClock },
    ],
  },
  {
    heading: "ERP Financials & Inventory",
    items: [
      { id: "inventory", label: "Inventory & Costing", icon: Boxes },
      { id: "profitability", label: "Profitability & Cash Flow", icon: Activity },
    ],
  },
  {
    heading: "Clinical & Practice OS",
    items: [
      { id: "patients", label: "Patients (SA MPI)", icon: Users },
      { id: "emr", label: "Modular Clinical EMR", icon: Stethoscope },
      { id: "billing", label: "SA Billing & Scrubber", icon: Receipt },
    ],
  },
  {
    heading: "Enterprise & Packaging",
    items: [
      { id: "reports", label: "Custom Report Builder", icon: FileBarChart2 },
      { id: "import", label: "Standalone CSV Import", icon: Upload },
      { id: "packages", label: "Package Studio & POPIA", icon: Layers },
    ],
  },
];

export default function HomePage() {
  const [tab, setTab] = useState("executive");
  const [context, setContext] = useState<any>(null);
  const [tenantKey, setTenantKey] = useState(0);
  const [error, setError] = useState("");

  async function loadContext() {
    try {
      setError("");
      const me = await apiFetch("/auth/me");
      setContext(me);
    } catch (err: any) {
      setError(err.message || "Unable to connect to MedVantage ZA API (http://localhost:8010)");
    }
  }

  useEffect(() => {
    loadContext();
  }, []);

  function switchTenant(id: string) {
    setActiveTenantId(id);
    setTenantKey((k) => k + 1);
    loadContext();
  }

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Executive Dark Sidebar */}
      <aside className="no-print flex w-64 shrink-0 flex-col bg-slate-950 text-slate-200">
        <div className="border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500 text-slate-950">
              <HeartPulse className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">MedVantage ZA</div>
              <div className="text-[10px] font-medium text-emerald-400">
                Practice ERP & Intelligence
              </div>
            </div>
          </div>

          {/* Multi-Practice / Billing Bureau Switcher */}
          {context?.accessible_tenants?.length > 0 && (
            <div className="mt-3">
              <label className="flex items-center gap-1 text-[10px] font-semibold uppercase text-slate-400">
                <Building2 className="h-3 w-3" /> Organisation / Bureau Client
              </label>
              <select
                value={context?.tenant?.id || ""}
                onChange={(e) => switchTenant(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-2 py-1.5 text-[11px] font-medium text-slate-100"
              >
                {context.accessible_tenants.map((t: any) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.deployment_mode})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((grp) => (
            <div key={grp.heading}>
              <div className="mb-1.5 px-2.5 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                {grp.heading}
              </div>
              <div className="space-y-0.5">
                {grp.items.map((item) => {
                  const Icon = item.icon;
                  const active = tab === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => setTab(item.id)}
                      className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition ${
                        active
                          ? "bg-emerald-600 text-white shadow-sm"
                          : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-800 px-4 py-3 text-[11px]">
          <div className="font-semibold text-white">
            {context?.practice?.trading_name || "Loading..."}
          </div>
          <div className="mt-0.5 font-mono text-[10px] text-slate-400">
            PCNS: {context?.practice?.bhf_pcns_number || "—"} · VAT: {context?.practice?.vat_number || "—"}
          </div>
          <div className="mt-1 inline-flex items-center gap-1 rounded bg-emerald-950 px-1.5 py-0.5 text-[10px] text-emerald-300">
            <FileSpreadsheet className="h-3 w-3" /> Synthetic SA Demo · POPIA Safe
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-6 lg:p-8" key={tenantKey}>
        {error ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800">
            <strong>Backend Connection Notice:</strong> {error}
          </div>
        ) : (
          <>
            {tab === "executive" && <ExecutiveView context={context} onNavigate={setTab} />}
            {tab === "ai-auditor" && <AiAuditorView onNavigate={setTab} />}
            {tab === "leakage" && <LeakageView />}
            {tab === "claims" && <ClaimsSwitchView context={context} />}
            {tab === "debtors" && <DebtorsView />}
            {tab === "capacity" && <CapacityDiaryView />}
            {tab === "inventory" && <InventoryProfitView initialSub="INVENTORY" />}
            {tab === "profitability" && <InventoryProfitView initialSub="PROFITABILITY" />}
            {tab === "patients" && <PatientsEmrBillingView context={context} initialSub="PATIENTS" />}
            {tab === "emr" && <PatientsEmrBillingView context={context} initialSub="EMR" />}
            {tab === "billing" && <PatientsEmrBillingView context={context} initialSub="BILLING" />}
            {tab === "reports" && <ReportsImportPackageView initialSub="REPORTS" onContextRefresh={loadContext} />}
            {tab === "import" && <ReportsImportPackageView initialSub="IMPORT" onContextRefresh={loadContext} />}
            {tab === "packages" && <ReportsImportPackageView initialSub="PACKAGES" onContextRefresh={loadContext} />}
          </>
        )}
      </main>
    </div>
  );
}
