"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  ShieldCheck,
  Sparkles,
  TrendingDown,
} from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

interface Props {
  onNavigate: (tab: string) => void;
}

export default function AiAuditorView({ onNavigate }: Props) {
  const [reportType, setReportType] = useState<"DAILY" | "WEEKLY" | "MONTHLY">("DAILY");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiFetch(`/intelligence/ai-auditor?report_type=${reportType}`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [reportType]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Bot className="h-6 w-6 text-emerald-600" />
            <h1 className="text-2xl font-bold text-slate-900">
              AI Practice Auditor & Briefings
            </h1>
          </div>
          <p className="text-sm text-slate-500">
            Deterministic, auditable financial & operational intelligence — zero patient PHI exposed.
          </p>
        </div>
        <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-white p-1">
          {(["DAILY", "WEEKLY", "MONTHLY"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setReportType(t)}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                reportType === t
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {t === "DAILY" ? "Daily Briefing" : t === "WEEKLY" ? "Weekly Summary" : "Monthly Health"}
            </button>
          ))}
        </div>
      </div>

      {loading || !data ? (
        <div className="rounded-xl border bg-white p-10 text-center text-sm text-slate-500">
          Running deterministic practice audit & generating executive narrative...
        </div>
      ) : (
        <>
          {/* Narrative Briefing Banner */}
          <div className="rounded-2xl bg-gradient-to-br from-slate-900 via-slate-800 to-emerald-950 p-6 text-white shadow-md">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex items-center gap-2 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300">
                <ShieldCheck className="h-3.5 w-3.5" />
                {data.popia_compliance_badge}
              </div>
              <span className="text-xs text-slate-400">
                Generated: {new Date(data.generated_at).toLocaleString("en-ZA")}
              </span>
            </div>
            <h2 className="mt-3 text-xl font-bold">{data.title}</h2>
            <p className="mt-2 max-w-4xl text-sm leading-relaxed text-slate-200">
              {data.executive_narrative}
            </p>
            <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-white/10 p-3">
                <div className="text-[11px] text-slate-300">Potentially Recoverable</div>
                <div className="mt-1 font-mono text-lg font-bold text-emerald-300">
                  {formatZAR(data.headline_metrics.potentially_recoverable_zar)}
                </div>
              </div>
              <div className="rounded-xl bg-white/10 p-3">
                <div className="text-[11px] text-slate-300">Revenue at Risk</div>
                <div className="mt-1 font-mono text-lg font-bold text-amber-300">
                  {formatZAR(data.headline_metrics.revenue_at_risk_zar)}
                </div>
              </div>
              <div className="rounded-xl bg-white/10 p-3">
                <div className="text-[11px] text-slate-300">Collection Rate</div>
                <div className="mt-1 font-mono text-lg font-bold text-white">
                  {data.headline_metrics.collection_rate_pct}%
                </div>
              </div>
              <div className="rounded-xl bg-white/10 p-3">
                <div className="text-[11px] text-slate-300">Net Profit Margin</div>
                <div className="mt-1 font-mono text-lg font-bold text-sky-300">
                  {data.headline_metrics.net_margin_pct}%
                </div>
              </div>
            </div>
          </div>

          {/* Findings Grid */}
          <div>
            <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Sparkles className="h-4 w-4 text-emerald-600" /> Auditable Findings & Financial Anomalies ({data.findings.length})
            </h3>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {data.findings.map((f: any, idx: number) => (
                <div
                  key={idx}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                          f.severity === "CRITICAL"
                            ? "bg-rose-100 text-rose-700"
                            : f.severity === "HIGH"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-blue-100 text-blue-700"
                        }`}
                      >
                        {f.severity} · {f.category}
                      </span>
                      <span className="font-mono text-sm font-bold text-slate-900">
                        {formatZAR(f.impact_zar)}
                      </span>
                    </div>
                    <h4 className="mt-2 text-sm font-bold text-slate-900">{f.headline}</h4>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600">{f.detail}</p>
                  </div>
                  <button
                    onClick={() => onNavigate(f.target_tab)}
                    className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:text-emerald-800"
                  >
                    Investigate source records <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Prioritised Action List & Cost Optimisation */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" /> Prioritised Administrative Action Plan
              </h3>
              <table className="w-full text-left text-xs">
                <thead className="border-b text-slate-500">
                  <tr>
                    <th className="py-2">Priority</th>
                    <th className="py-2">Recommended Action</th>
                    <th className="py-2">Owner</th>
                    <th className="py-2">Effort</th>
                    <th className="py-2 text-right">Impact (ZAR)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.prioritised_actions.map((a: any, i: number) => (
                    <tr key={i}>
                      <td className="py-2.5 font-bold text-rose-600">P{a.priority}</td>
                      <td className="py-2.5 font-medium text-slate-800">{a.action}</td>
                      <td className="py-2.5 text-slate-600">{a.owner}</td>
                      <td className="py-2.5 text-slate-500">{a.effort}</td>
                      <td className="py-2.5 text-right font-mono font-semibold text-emerald-700">
                        {formatZAR(a.impact_zar)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
                <TrendingDown className="h-4 w-4 text-blue-600" /> Cost & Margin Optimisation
              </h3>
              <div className="space-y-3">
                {data.cost_optimisations.map((c: any, i: number) => (
                  <div key={i} className="rounded-lg border border-blue-100 bg-blue-50/50 p-3">
                    <div className="text-xs font-semibold text-slate-800">{c.title}</div>
                    <div className="mt-1 font-mono text-sm font-bold text-blue-700">
                      Est. {formatZAR(c.estimated_annual_saving_zar)} / yr
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
