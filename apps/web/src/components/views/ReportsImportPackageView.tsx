"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, FileSpreadsheet, Layers, ShieldAlert, Upload } from "lucide-react";
import { apiFetch, downloadExport, formatZAR } from "@/lib/api";

const SAMPLE_GOODX_CSV = `InvoiceNo,ServiceDate,Scheme,TotalAmount,PaidAmount,Category
GDX-2026-901,2026-12-02,DISC,1480.00,1480.00,CONSULTATION
GDX-2026-902,2026-12-03,GEMS,2150.00,0.00,PROCEDURE
GDX-2026-902,2026-12-03,GEMS,2150.00,0.00,PROCEDURE
GDX-2026-903,2026-12-05,BONI,1890.00,950.00,DENTAL`;

export default function ReportsImportPackageView({
  initialSub,
  onContextRefresh,
}: {
  initialSub?: "REPORTS" | "IMPORT" | "PACKAGES";
  onContextRefresh: () => void;
}) {
  const [sub, setSub] = useState<"REPORTS" | "IMPORT" | "PACKAGES">(initialSub || "REPORTS");
  const [toast, setToast] = useState("");

  // Custom Report Builder
  const [dataset, setDataset] = useState("billing");
  const [dimension, setDimension] = useState("scheme_code");
  const [chartType, setChartType] = useState("BAR");
  const [repName, setRepName] = useState("");
  const [reportData, setReportData] = useState<any>(null);
  const [savedReports, setSavedReports] = useState<any[]>([]);

  // Standalone CSV Importer
  const [impDataset, setImpDataset] = useState("BILLING");
  const [sourceSys, setSourceSys] = useState("GoodX / External SA PMS");
  const [csvText, setCsvText] = useState(SAMPLE_GOODX_CSV);
  const [mapping, setMapping] = useState<Record<string, string>>({
    invoice_number: "InvoiceNo",
    service_date: "ServiceDate",
    scheme_code: "Scheme",
    total_zar: "TotalAmount",
    paid_zar: "PaidAmount",
    revenue_category: "Category",
  });
  const [impResult, setImpResult] = useState<any>(null);
  const [impJobs, setImpJobs] = useState<any[]>([]);

  // Package & Specialty Studio + POPIA Audit
  const [catalog, setCatalog] = useState<any>(null);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [bgReason, setBgReason] = useState("");

  useEffect(() => {
    if (initialSub) setSub(initialSub);
  }, [initialSub]);

  async function runReport(saveTemplate = false) {
    const res = await apiFetch("/intelligence/reports/run", {
      method: "POST",
      body: JSON.stringify({
        name: repName || `${dataset.toUpperCase()} by ${dimension}`,
        dataset,
        dimension,
        chart_type: chartType,
        save_template: saveTemplate,
      }),
    });
    setReportData(res);
    if (saveTemplate) {
      setToast("Custom report template saved.");
      setSavedReports(await apiFetch("/intelligence/reports/saved"));
    }
  }

  async function loadAll() {
    const [sr, jobs, cat, logs] = await Promise.all([
      apiFetch("/intelligence/reports/saved"),
      apiFetch("/intelligence/standalone/jobs"),
      apiFetch("/packages/catalog"),
      apiFetch("/audit/logs?limit=25"),
    ]);
    setSavedReports(sr);
    setImpJobs(jobs);
    setCatalog(cat);
    setAuditLogs(logs);
  }

  useEffect(() => {
    loadAll();
    runReport(false);
  }, []);

  async function runImport(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiFetch("/intelligence/standalone/import", {
      method: "POST",
      body: JSON.stringify({
        dataset_type: impDataset,
        source_system: sourceSys,
        filename: `${sourceSys.toLowerCase().replace(/\W+/g, "_")}.csv`,
        csv_text: csvText,
        mapping,
      }),
    });
    setImpResult(res);
    setToast(`Imported ${res.imported_rows} rows (${res.duplicate_rows} duplicates skipped) & triggered 12-rule leakage audit!`);
    setImpJobs(await apiFetch("/intelligence/standalone/jobs"));
  }

  async function toggleModule(key: string, nextVal: boolean) {
    await apiFetch(`/packages/modules/${key}`, { method: "PATCH", body: JSON.stringify({ is_enabled: nextVal }) });
    await loadAll();
    onContextRefresh();
  }

  async function togglePack(code: string, nextVal: boolean) {
    await apiFetch(`/packages/specialties/${code}`, { method: "PATCH", body: JSON.stringify({ is_enabled: nextVal }) });
    await loadAll();
    onContextRefresh();
  }

  async function changeSwitch(provider: string) {
    await apiFetch("/packages/switch-provider", { method: "PATCH", body: JSON.stringify({ default_switch_provider: provider }) });
    setToast(`Active Pluggable EDI Switch switched to ${provider}`);
    await loadAll();
    onContextRefresh();
  }

  async function triggerBreakGlass(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/audit/break-glass", {
      method: "POST",
      body: JSON.stringify({ resource_type: "PATIENT_RECORD", resource_id: "EMERGENCY-ACCESS", reason: bgReason }),
    });
    setBgReason("");
    setToast("POPIA Break-Glass logged & Practice Manager alerted.");
    setAuditLogs(await apiFetch("/audit/logs?limit=25"));
  }

  const metricKey =
    dataset === "billing" ? "total_zar" :
    dataset === "claims" ? "submitted_zar" :
    dataset === "expenses" ? "amount_zar" : "financial_value_zar";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {sub === "REPORTS"
              ? "Custom Report Builder & Export Engine"
              : sub === "IMPORT"
              ? "Standalone Edition — Configurable CSV/Excel Mapping Engine"
              : "Customer Package Studio, Specialty Packs & POPIA Audit"}
          </h1>
          <p className="text-sm text-slate-500">
            {sub === "REPORTS"
              ? "Combine metrics, dimensions, groupings & visualisations; save reusable templates and export to Excel/CSV/PDF."
              : sub === "IMPORT"
              ? "Ingest exports from GoodX, Elixir, Healthbridge or MedEDI with column mapping, duplicate detection & reconciliation."
              : "Provision custom discipline packages per customer, swap pluggable SA EDI switches & audit POPIA access."}
          </p>
        </div>
        <div className="flex rounded-lg border bg-white p-1">
          {(["REPORTS", "IMPORT", "PACKAGES"] as const).map((t) => (
            <button key={t} onClick={() => setSub(t)} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${sub === t ? "bg-slate-900 text-white" : "text-slate-600"}`}>
              {t === "REPORTS" ? "Report Builder" : t === "IMPORT" ? "Standalone Import" : "Package Studio & POPIA"}
            </button>
          ))}
        </div>
      </div>

      {toast && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {toast}
        </div>
      )}

      {sub === "REPORTS" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
          <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Report Configuration</h2>
            <div className="space-y-3 text-xs">
              <div>
                <label className="font-semibold text-slate-600">Dataset</label>
                <select value={dataset} onChange={(e) => setDataset(e.target.value)} className="mt-1 w-full rounded-lg border px-2.5 py-1.5">
                  <option value="billing">Billing & Collections</option>
                  <option value="claims">Medical Aid Claims</option>
                  <option value="expenses">Operating Expenditure</option>
                  <option value="leakage">Revenue Leakage Exceptions</option>
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">Group By Dimension</label>
                <select value={dimension} onChange={(e) => setDimension(e.target.value)} className="mt-1 w-full rounded-lg border px-2.5 py-1.5">
                  <option value="scheme_code">Medical Scheme</option>
                  <option value="provider">Practitioner</option>
                  <option value="branch">Branch</option>
                  <option value="month">Month</option>
                  <option value="revenue_category">Revenue Category</option>
                  <option value="status">Status</option>
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">Visualisation</label>
                <select value={chartType} onChange={(e) => setChartType(e.target.value)} className="mt-1 w-full rounded-lg border px-2.5 py-1.5">
                  <option value="BAR">Bar Chart + Pivot Table</option>
                  <option value="LINE">Trend Line Chart + Table</option>
                  <option value="TABLE">Table Only</option>
                </select>
              </div>
              <input value={repName} onChange={(e) => setRepName(e.target.value)} placeholder="Template name (optional)" className="w-full rounded-lg border px-2.5 py-1.5" />
              <div className="flex gap-2">
                <button onClick={() => runReport(false)} className="flex-1 rounded-lg bg-slate-900 py-2 font-semibold text-white">Run</button>
                <button onClick={() => runReport(true)} className="flex-1 rounded-lg border border-emerald-600 py-2 font-semibold text-emerald-700">Save</button>
              </div>
              <div className="flex gap-2 border-t pt-3">
                <button onClick={() => downloadExport(dataset, dimension, "xlsx")} className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg bg-emerald-50 py-1.5 font-semibold text-emerald-800">
                  <FileSpreadsheet className="h-3.5 w-3.5" /> Excel
                </button>
                <button onClick={() => downloadExport(dataset, dimension, "csv")} className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg bg-slate-100 py-1.5 font-semibold text-slate-700">
                  <Download className="h-3.5 w-3.5" /> CSV
                </button>
              </div>
            </div>
            <div className="border-t pt-3">
              <div className="mb-2 text-xs font-bold text-slate-700">Saved Templates</div>
              <div className="space-y-1.5">
                {savedReports.map((sr) => (
                  <button
                    key={sr.id}
                    onClick={() => {
                      setDataset(sr.config.dataset || "billing");
                      setDimension(sr.config.dimension || "scheme_code");
                      setChartType(sr.config.chart_type || "BAR");
                    }}
                    className="block w-full rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-left text-[11px] font-medium text-slate-800 hover:border-emerald-300"
                  >
                    {sr.name}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-3">
            {reportData && chartType !== "TABLE" && (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  {chartType === "LINE" ? (
                    <LineChart data={reportData.rows || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="dimension" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: any) => formatZAR(Number(v))} />
                      <Line type="monotone" dataKey={metricKey} stroke="#10b981" strokeWidth={2.5} />
                    </LineChart>
                  ) : (
                    <BarChart data={reportData.rows || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="dimension" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: any) => formatZAR(Number(v))} />
                      <Bar dataKey={metricKey} fill="#0f172a" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  )}
                </ResponsiveContainer>
              </div>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b bg-slate-50 text-slate-600">
                  <tr>
                    {reportData?.rows?.[0] &&
                      Object.keys(reportData.rows[0]).map((col) => (
                        <th key={col} className="px-3 py-2 uppercase">{col.replace(/_/g, " ")}</th>
                      ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(reportData?.rows || []).map((row: any, i: number) => (
                    <tr key={i}>
                      {Object.entries(row).map(([k, v]: [string, any]) => (
                        <td key={k} className={`px-3 py-2 ${k.endsWith("_zar") ? "font-mono font-semibold" : ""}`}>
                          {k.endsWith("_zar") ? formatZAR(v) : String(v)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {sub === "IMPORT" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <form onSubmit={runImport} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 text-xs shadow-sm">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Upload className="h-4 w-4 text-emerald-600" /> External PMS CSV Ingestion & Column Mapper
            </h2>
            <div className="grid grid-cols-2 gap-2">
              <select value={impDataset} onChange={(e) => setImpDataset(e.target.value)} className="rounded-lg border px-2.5 py-1.5">
                <option value="BILLING">Billing / Invoices Export</option>
                <option value="EXPENSES">Operating Expenses Export</option>
                <option value="BANK">Bank Statement Export</option>
              </select>
              <input value={sourceSys} onChange={(e) => setSourceSys(e.target.value)} className="rounded-lg border px-2.5 py-1.5" />
            </div>
            <div>
              <label className="font-semibold text-slate-600">CSV Payload (Pre-loaded with GoodX sample incl. 1 duplicate row)</label>
              <textarea rows={6} value={csvText} onChange={(e) => setCsvText(e.target.value)} className="mt-1 w-full rounded-lg border p-2 font-mono text-[11px]" />
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <div className="mb-1.5 font-bold text-slate-700">Configurable Column Mapping</div>
              <div className="grid grid-cols-2 gap-2">
                {Object.entries(mapping).map(([target, src]) => (
                  <div key={target} className="flex items-center gap-1">
                    <span className="w-28 truncate font-mono text-[10px] text-slate-500">{target} ←</span>
                    <input value={src} onChange={(e) => setMapping({ ...mapping, [target]: e.target.value })} className="w-full rounded border bg-white px-2 py-1 font-mono text-[11px]" />
                  </div>
                ))}
              </div>
            </div>
            <button type="submit" className="w-full rounded-lg bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-700">
              Validate, Deduplicate, Import & Run Leakage Audit
            </button>
          </form>

          <div className="space-y-4">
            {impResult && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs">
                <div className="font-bold text-emerald-900">Import Reconciliation Complete</div>
                <div className="mt-2 grid grid-cols-3 gap-2 font-mono">
                  <div>Imported: <strong>{impResult.imported_rows}</strong></div>
                  <div>Duplicates Caught: <strong>{impResult.duplicate_rows}</strong></div>
                  <div>Value: <strong>{formatZAR(impResult.total_value_zar)}</strong></div>
                </div>
                <div className="mt-2 text-[11px] text-emerald-800">
                  12-Rule Leakage Engine automatically scanned newly imported rows (+{impResult.leakage_audit_triggered?.created || 0} new exceptions).
                </div>
              </div>
            )}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">Recent Standalone Import Jobs</h3>
              <div className="space-y-2 text-xs">
                {impJobs.length === 0 ? (
                  <p className="text-slate-500">No external CSV imports run yet. Click Import on the left to test!</p>
                ) : (
                  impJobs.map((j) => (
                    <div key={j.id} className="rounded-lg bg-slate-50 p-3">
                      <div className="flex justify-between font-semibold">
                        <span>{j.source_system} ({j.dataset_type})</span>
                        <span className="text-emerald-700">{j.imported_rows}/{j.total_rows} imported</span>
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-500">
                        Duplicates skipped: {j.duplicate_rows} · Errors: {j.error_rows} · Value: {formatZAR(j.reconciliation_summary?.total_value_zar)}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {sub === "PACKAGES" && catalog && (
        <div className="space-y-6">
          {/* Pluggable EDI Switch Selector */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Layers className="h-4 w-4 text-emerald-600" /> Pluggable South African EDI Switch Adapter
            </h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              {catalog.switch_adapters.map((sw: any) => {
                const active = catalog.active_switch_provider === sw.code;
                return (
                  <button
                    key={sw.code}
                    onClick={() => changeSwitch(sw.code)}
                    className={`rounded-xl border p-3 text-left text-xs transition ${
                      active ? "border-emerald-500 bg-emerald-50 ring-2 ring-emerald-200" : "border-slate-200 hover:border-slate-400"
                    }`}
                  >
                    <div className="font-bold text-slate-900">{sw.name}</div>
                    <div className="mt-1 font-mono text-[10px] text-emerald-700">{active ? "ACTIVE ADAPTER" : sw.status}</div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* ERP Modules */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">Modular ERP Subscription Entitlements</h3>
              <div className="space-y-2">
                {catalog.modules.map((m: any) => (
                  <div key={m.key} className="flex items-center justify-between gap-3 rounded-lg border border-slate-100 bg-slate-50 p-3">
                    <div>
                      <div className="text-xs font-bold text-slate-900">{m.name}</div>
                      <div className="text-[11px] text-slate-500">{m.description}</div>
                    </div>
                    <button
                      onClick={() => toggleModule(m.key, !m.is_enabled)}
                      className={`shrink-0 rounded-full px-3 py-1 text-[11px] font-bold ${m.is_enabled ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-600"}`}
                    >
                      {m.is_enabled ? "Enabled" : "Disabled"}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* 10 SA BHF Specialty Niche Packs */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">South African BHF Specialty Niche Packs (All Disciplines)</h3>
              <div className="space-y-2">
                {catalog.specialty_packs.map((p: any) => (
                  <div key={p.code} className="flex items-center justify-between gap-3 rounded-lg border border-slate-100 bg-slate-50 p-3">
                    <div>
                      <div className="text-xs font-bold text-slate-900">
                        {p.name}{" "}
                        <span className="ml-1 font-mono text-[10px] text-slate-500">BHF {(p.bhf_disciplines || []).join("/")}</span>
                      </div>
                      <div className="text-[11px] text-slate-500">{p.description}</div>
                    </div>
                    <button
                      onClick={() => togglePack(p.code, !p.is_enabled)}
                      className={`shrink-0 rounded-full px-3 py-1 text-[11px] font-bold ${p.is_enabled ? "bg-slate-900 text-white" : "bg-slate-200 text-slate-600"}`}
                    >
                      {p.is_enabled ? "Active" : "Off"}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* POPIA Break-Glass & Immutable Audit Trail */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <form onSubmit={triggerBreakGlass} className="rounded-xl border border-rose-200 bg-rose-50/40 p-5 text-xs shadow-sm">
              <h3 className="flex items-center gap-2 text-sm font-bold text-rose-800">
                <ShieldAlert className="h-4 w-4" /> POPIA Emergency Break-Glass Override
              </h3>
              <p className="mt-1 text-slate-600">
                Requires written justification (min 10 chars) and writes an immutable security alert for the Information Officer.
              </p>
              <textarea
                required
                minLength={10}
                rows={3}
                value={bgReason}
                onChange={(e) => setBgReason(e.target.value)}
                placeholder="e.g. Emergency anaphylaxis admission — accessing restricted patient allergies..."
                className="mt-3 w-full rounded-lg border bg-white p-2"
              />
              <button type="submit" className="mt-2 w-full rounded-lg bg-rose-700 py-2 font-semibold text-white hover:bg-rose-800">
                Log Break-Glass Access
              </button>
            </form>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
              <h3 className="mb-3 text-sm font-bold text-slate-900">Immutable POPIA & HPCSA Security Audit Log</h3>
              <div className="max-h-64 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 border-b bg-slate-50 text-slate-500">
                    <tr>
                      <th className="py-1.5 px-2">Timestamp</th>
                      <th className="py-1.5 px-2">Action</th>
                      <th className="py-1.5 px-2">Resource</th>
                      <th className="py-1.5 px-2">Break-Glass / Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {auditLogs.map((l) => (
                      <tr key={l.id}>
                        <td className="py-1.5 px-2 font-mono text-[10px]">{new Date(l.created_at).toLocaleString("en-ZA")}</td>
                        <td className="py-1.5 px-2 font-semibold text-slate-800">{l.action}</td>
                        <td className="py-1.5 px-2 font-mono text-[10px]">{l.resource_type}</td>
                        <td className="py-1.5 px-2 text-[11px]">
                          {l.is_break_glass ? (
                            <span className="rounded bg-rose-100 px-1.5 py-0.5 font-bold text-rose-800">BREAK-GLASS: {l.break_glass_reason}</span>
                          ) : (
                            <span className="text-slate-500">{JSON.stringify(l.details)}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
