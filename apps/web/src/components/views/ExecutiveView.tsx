"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Download,
  FileSpreadsheet,
  Printer,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { apiFetch, downloadExport, formatZAR } from "@/lib/api";

interface Props {
  context: any;
  onNavigate: (tab: string) => void;
}

export default function ExecutiveView({ context, onNavigate }: Props) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [granularity, setGranularity] = useState("month");
  const [branchId, setBranchId] = useState("");
  const [providerId, setProviderId] = useState("");
  const [schemeCode, setSchemeCode] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  async function load() {
    setLoading(true);
    try {
      const qs = new URLSearchParams({ granularity });
      if (branchId) qs.append("branch_ids", branchId);
      if (providerId) qs.append("provider_ids", providerId);
      if (schemeCode) qs.append("scheme_codes", schemeCode);
      if (dateFrom) qs.append("date_from", dateFrom);
      if (dateTo) qs.append("date_to", dateTo);
      const res = await apiFetch(`/intelligence/executive?${qs.toString()}`);
      setData(res);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [granularity, branchId, providerId, schemeCode, dateFrom, dateTo]);

  const k = data?.kpis || {};

  const kpiCards = [
    {
      label: "Total Revenue Billed",
      value: formatZAR(k.total_billed_zar),
      delta: k.billed_delta_pct,
      sub: `${k.completed_appointments || 0} completed consults`,
      accent: "text-slate-900",
    },
    {
      label: "Total Collected (Cash In)",
      value: formatZAR(k.total_collected_zar),
      delta: k.collected_delta_pct,
      sub: `Collection rate: ${k.collection_rate_pct || 0}%`,
      accent: "text-emerald-700",
    },
    {
      label: "Outstanding Medical Aid",
      value: formatZAR(k.outstanding_medical_aid_zar),
      sub: `Avg turnaround: ${k.avg_payment_turnaround_days || 0}d`,
      accent: "text-blue-700",
      onClick: () => onNavigate("debtors"),
    },
    {
      label: "Outstanding Patient & Co-Pays",
      value: formatZAR(k.outstanding_patient_zar),
      sub: "Click to open Debtors 0–180+d",
      accent: "text-amber-700",
      onClick: () => onNavigate("debtors"),
    },
    {
      label: "Potentially Recoverable",
      value: formatZAR(k.potentially_recoverable_zar),
      sub: "Zero double-counting · Click to recover",
      accent: "text-rose-700",
      highlight: true,
      onClick: () => onNavigate("leakage"),
    },
    {
      label: "Revenue at Risk",
      value: formatZAR(k.revenue_at_risk_zar),
      sub: `Verified recovered: ${formatZAR(k.verified_recovered_zar)}`,
      accent: "text-orange-700",
      onClick: () => onNavigate("leakage"),
    },
    {
      label: "Gross Profit & Margin",
      value: formatZAR(k.gross_profit_zar),
      sub: `${k.gross_margin_pct || 0}% gross margin after consumables`,
      accent: "text-emerald-800",
      onClick: () => onNavigate("profitability"),
    },
    {
      label: "Net Operating Profit",
      value: formatZAR(k.net_profit_zar),
      delta: k.net_profit_delta_pct,
      sub: `OpEx: ${formatZAR(k.operational_expenditure_zar)} (${k.net_margin_pct || 0}% net)`,
      accent: k.net_profit_zar >= 0 ? "text-emerald-700" : "text-rose-700",
      onClick: () => onNavigate("profitability"),
    },
    {
      label: "Claims Rejection Rate",
      value: `${k.claims_rejection_rate_pct || 0}%`,
      sub: "Click for scheme & reason matrix",
      accent: (k.claims_rejection_rate_pct || 0) > 10 ? "text-rose-600" : "text-slate-900",
      onClick: () => onNavigate("claims"),
    },
    {
      label: "Appointment Utilisation",
      value: `${k.appointment_utilisation_pct || 0}%`,
      sub: `${k.patient_volumes || 0} unique patients · Est. missed ${formatZAR(k.estimated_missed_revenue_zar)}`,
      accent: "text-indigo-700",
      onClick: () => onNavigate("capacity"),
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Executive Practice Intelligence
          </h1>
          <p className="text-sm text-slate-500">
            Real-time financial, revenue assurance, claims & capacity performance
            {data?.period ? ` (${data.period.date_from} → ${data.period.date_to})` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 no-print">
          <button
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
          <button
            onClick={() => downloadExport("billing", "scheme_code", "xlsx")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800 hover:bg-emerald-100"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" /> Export Excel
          </button>
          <button
            onClick={() => downloadExport("billing", "provider", "csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" /> CSV
          </button>
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Printer className="h-3.5 w-3.5" /> Print PDF
          </button>
        </div>
      </div>

      {/* Multi-Dimensional Filter Bar */}
      <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-6 no-print">
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">
            Granularity
          </label>
          <select
            value={granularity}
            onChange={(e) => setGranularity(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs"
          >
            <option value="day">Daily</option>
            <option value="week">Weekly</option>
            <option value="month">Monthly</option>
            <option value="quarter">Quarterly</option>
            <option value="year">Annual</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">
            Branch
          </label>
          <select
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Branches</option>
            {(context?.branches || []).map((b: any) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">
            Practitioner
          </label>
          <select
            value={providerId}
            onChange={(e) => setProviderId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Practitioners</option>
            {(context?.providers || []).map((p: any) => (
              <option key={p.id} value={p.id}>
                {p.title} {p.full_name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">
            Medical Scheme
          </label>
          <select
            value={schemeCode}
            onChange={(e) => setSchemeCode(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs"
          >
            <option value="">All Schemes + Private</option>
            <option value="DISC">Discovery Health</option>
            <option value="BONI">Bonitas</option>
            <option value="GEMS">GEMS</option>
            <option value="MOME">Momentum Health</option>
            <option value="MEDI">Medihelp</option>
            <option value="BEST">Bestmed</option>
            <option value="PRIVATE">Private / Cash / COIDA</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">
            From Date
          </label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">
            To Date
          </label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs"
          />
        </div>
      </div>

      {/* KPI Grid */}
      {loading && !data ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading South African Practice Intelligence metrics...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {kpiCards.map((c) => (
              <div
                key={c.label}
                onClick={c.onClick}
                className={`rounded-xl border p-4 shadow-sm transition ${
                  c.highlight
                    ? "border-rose-200 bg-rose-50/60"
                    : "border-slate-200 bg-white"
                } ${c.onClick ? "cursor-pointer hover:border-emerald-400 hover:shadow" : ""}`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">
                    {c.label}
                  </span>
                  {c.delta !== undefined && c.delta !== null && (
                    <span
                      className={`inline-flex items-center text-[11px] font-semibold ${
                        c.delta >= 0 ? "text-emerald-600" : "text-rose-600"
                      }`}
                    >
                      {c.delta >= 0 ? (
                        <ArrowUpRight className="h-3 w-3" />
                      ) : (
                        <ArrowDownRight className="h-3 w-3" />
                      )}
                      {Math.abs(c.delta)}%
                    </span>
                  )}
                </div>
                <div className={`mt-2 text-xl font-bold ${c.accent}`}>
                  {c.value}
                </div>
                <div className="mt-1 text-[11px] text-slate-500">{c.sub}</div>
              </div>
            ))}
          </div>

          {/* Charts & Non-Double-Counted Exposure */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">
                    Billed Revenue vs Collected Cash vs Net Profit (ZAR)
                  </h2>
                  <p className="text-xs text-slate-500">
                    Historical trend comparison across active filters
                  </p>
                </div>
                <TrendingUp className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.trend || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => formatZAR(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="billed_zar" name="Billed (ZAR)" fill="#0f172a" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="collected_zar" name="Collected (ZAR)" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="net_profit_zar" name="Net Profit (ZAR)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">
                    Revenue Exposure Classification
                  </h2>
                  <p className="text-xs text-slate-500">
                    Strictly separated without double-counting
                  </p>
                </div>
                <ShieldAlert className="h-4 w-4 text-rose-600" />
              </div>
              <div className="space-y-3">
                {(data?.exposure_breakdown_no_double_count || []).map((row: any) => (
                  <div
                    key={row.bucket}
                    onClick={() => onNavigate(row.bucket === "ESTIMATED_MISSED_REVENUE" ? "capacity" : "leakage")}
                    className="cursor-pointer rounded-lg border border-slate-100 bg-slate-50 p-3 hover:border-slate-300"
                  >
                    <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
                      <span>{row.label}</span>
                      <span className="font-mono text-sm text-slate-900">
                        {formatZAR(row.amount_zar)}
                      </span>
                    </div>
                    <div className="mt-1 text-[11px] text-slate-500">
                      Bucket: <span className="font-mono">{row.bucket}</span>
                    </div>
                  </div>
                ))}
              </div>
              <button
                onClick={() => onNavigate("ai-auditor")}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                <AlertTriangle className="h-3.5 w-3.5" /> Open AI Practice Auditor Briefing
              </button>
            </div>
          </div>

          {/* Branch & Practitioner Drill-Down */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">
                Performance by Branch
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2">Branch</th>
                      <th className="py-2 text-right">Invoices</th>
                      <th className="py-2 text-right">Billed</th>
                      <th className="py-2 text-right">Collected</th>
                      <th className="py-2 text-right">Outstanding</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(data?.by_branch || []).map((b: any) => (
                      <tr key={b.branch_id} className="hover:bg-slate-50">
                        <td className="py-2.5 font-medium text-slate-800">{b.branch_name}</td>
                        <td className="py-2.5 text-right">{b.invoices}</td>
                        <td className="py-2.5 text-right font-mono">{formatZAR(b.billed_zar)}</td>
                        <td className="py-2.5 text-right font-mono text-emerald-700">{formatZAR(b.collected_zar)}</td>
                        <td className="py-2.5 text-right font-mono text-amber-700">{formatZAR(b.outstanding_zar)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">
                Performance by Practitioner & Discipline
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2">Practitioner</th>
                      <th className="py-2">Specialty Pack</th>
                      <th className="py-2 text-right">Billed</th>
                      <th className="py-2 text-right">Collected</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(data?.by_provider || []).map((p: any) => (
                      <tr key={p.provider_id} className="hover:bg-slate-50">
                        <td className="py-2.5 font-medium text-slate-800">{p.provider_name}</td>
                        <td className="py-2.5">
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-700">
                            {p.discipline}
                          </span>
                        </td>
                        <td className="py-2.5 text-right font-mono">{formatZAR(p.billed_zar)}</td>
                        <td className="py-2.5 text-right font-mono text-emerald-700">{formatZAR(p.collected_zar)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
