"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CheckCircle2, Clock, Radio, RotateCcw, ShieldCheck } from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

export default function ClaimsSwitchView({ context }: { context: any }) {
  const [data, setData] = useState<any>(null);
  const [mbvForm, setMbvForm] = useState({
    scheme_code: "DISC",
    membership_number: "DISC400017",
    dependant_code: "00",
  });
  const [mbvRes, setMbvRes] = useState<any>(null);
  const [msg, setMsg] = useState("");

  async function load() {
    const res = await apiFetch("/intelligence/claims");
    setData(res);
  }

  useEffect(() => {
    load();
  }, []);

  async function runMbv(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiFetch("/switching/mbv", {
      method: "POST",
      body: JSON.stringify(mbvForm),
    });
    setMbvRes(res);
  }

  async function resubmit(claimId: string) {
    setMsg("");
    const res = await apiFetch(`/switching/claims/${claimId}/resubmit`, {
      method: "POST",
      body: JSON.stringify({
        corrected_external_cause: "W19.9",
        pre_auth_number: "AUTH-RESUB-2026",
        professional_approval_by: context?.user?.full_name || "Dr Thabo Mokoena (MP0784512)",
      }),
    });
    setMsg(`Resubmitted claim ${claimId.slice(0, 8)} — Status: ${res.status} (Approved ${formatZAR(res.approved_amount_zar)})`);
    await load();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Medical Aid Claims Intelligence & EDI Switch Gateway
          </h1>
          <p className="text-sm text-slate-500">
            Active Pluggable Switch:{" "}
            <span className="font-mono font-bold text-emerald-700">
              {context?.practice?.default_switch_provider || "SIMULATOR"}
            </span>{" "}
            · 120-day cutoff radar, rejection analysis, SLA turnaround & live MBV/RTCC.
          </p>
        </div>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {msg}
        </div>
      )}

      {/* Claims Funnel + Expected vs Actual */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
        {(data?.funnel || []).map((f: any) => (
          <div key={f.status} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-[11px] font-semibold uppercase text-slate-500">{f.status}</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">{f.count}</div>
            <div className="mt-0.5 font-mono text-xs text-slate-600">{formatZAR(f.amount_zar)}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Turnaround & Reimbursement by Scheme */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h2 className="mb-3 text-sm font-bold text-slate-900">
            Scheme Performance, Rejection Rate & Turnaround Time vs SLA
          </h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_scheme || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="scheme_code" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="avg_turnaround_days" name="Avg Days to Pay" fill="#0f172a" radius={[4, 4, 0, 0]} />
                <Bar dataKey="sla_days" name="Scheme SLA (Days)" fill="#94a3b8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b text-slate-500">
                <tr>
                  <th className="py-2">Medical Scheme</th>
                  <th className="py-2 text-right">Claims</th>
                  <th className="py-2 text-right">Rej %</th>
                  <th className="py-2 text-right">Submitted</th>
                  <th className="py-2 text-right">Paid</th>
                  <th className="py-2 text-right">Avg TAT</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.by_scheme || []).map((s: any) => (
                  <tr key={s.scheme_code}>
                    <td className="py-2 font-medium text-slate-800">{s.scheme_name}</td>
                    <td className="py-2 text-right">{s.submitted}</td>
                    <td className={`py-2 text-right font-semibold ${s.rejection_rate_pct > 15 ? "text-rose-600" : "text-slate-700"}`}>
                      {s.rejection_rate_pct}%
                    </td>
                    <td className="py-2 text-right font-mono">{formatZAR(s.submitted_zar)}</td>
                    <td className="py-2 text-right font-mono text-emerald-700">{formatZAR(s.paid_zar)}</td>
                    <td className="py-2 text-right">
                      <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${s.sla_breached ? "bg-rose-100 text-rose-700" : "bg-emerald-100 text-emerald-700"}`}>
                        {s.avg_turnaround_days}d / {s.sla_days}d SLA
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Live Pluggable EDI Switch MBV Tester */}
        <div className="space-y-4">
          <div className="rounded-xl border border-emerald-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Radio className="h-4 w-4 text-emerald-600" /> Live Switch: Member Benefit Validation (MBV)
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Test real-time eligibility via active switch adapter. Try dependant <code className="font-mono">99</code> or member ending <code className="font-mono">000</code> to simulate scheme edge cases.
            </p>
            <form onSubmit={runMbv} className="mt-3 space-y-2.5">
              <select
                value={mbvForm.scheme_code}
                onChange={(e) => setMbvForm({ ...mbvForm, scheme_code: e.target.value })}
                className="w-full rounded-lg border px-2.5 py-1.5 text-xs"
              >
                <option value="DISC">Discovery Health (DISC)</option>
                <option value="BONI">Bonitas (BONI)</option>
                <option value="GEMS">GEMS</option>
                <option value="MOME">Momentum (MOME)</option>
                <option value="MEDI">Medihelp (MEDI)</option>
              </select>
              <div className="grid grid-cols-3 gap-2">
                <input
                  value={mbvForm.membership_number}
                  onChange={(e) => setMbvForm({ ...mbvForm, membership_number: e.target.value })}
                  placeholder="Membership No"
                  className="col-span-2 rounded-lg border px-2.5 py-1.5 text-xs font-mono"
                />
                <input
                  value={mbvForm.dependant_code}
                  onChange={(e) => setMbvForm({ ...mbvForm, dependant_code: e.target.value })}
                  placeholder="Dep (00)"
                  className="rounded-lg border px-2.5 py-1.5 text-xs font-mono"
                />
              </div>
              <button
                type="submit"
                className="w-full rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Verify Live Scheme Eligibility
              </button>
            </form>
            {mbvRes && (
              <div
                className={`mt-3 rounded-lg p-3 text-xs ${
                  mbvRes.eligible_for_claiming
                    ? "border border-emerald-200 bg-emerald-50 text-emerald-900"
                    : "border border-rose-200 bg-rose-50 text-rose-900"
                }`}
              >
                <div className="font-bold">
                  {mbvRes.status} · {mbvRes.network_dsp_status}
                </div>
                <div className="mt-1">{mbvRes.message}</div>
                <div className="mt-1 font-mono text-[11px]">
                  MSA Available: {formatZAR(mbvRes.msa_available_zar)} · PMB Active: {mbvRes.pmb_active ? "Yes" : "No"}
                </div>
              </div>
            )}
          </div>

          {/* 120-Day Deadline Radar */}
          <div className="rounded-xl border border-rose-200 bg-white p-5 shadow-sm">
            <h3 className="flex items-center gap-2 text-sm font-bold text-rose-800">
              <Clock className="h-4 w-4" /> 120-Day Statutory Cutoff Radar ({(data?.deadline_radar || []).length})
            </h3>
            <div className="mt-3 space-y-2">
              {(data?.deadline_radar || []).map((d: any) => (
                <div key={d.claim_id} className="rounded-lg border border-rose-100 bg-rose-50/50 p-2.5 text-xs">
                  <div className="flex justify-between font-semibold">
                    <span>{d.invoice_number} ({d.scheme_code})</span>
                    <span className="font-mono text-rose-700">
                      {d.days_remaining < 0 ? `${Math.abs(d.days_remaining)}d EXPIRED` : `${d.days_remaining}d left`}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-slate-600">
                    <span>{formatZAR(d.amount_zar)}</span>
                    <button
                      onClick={() => resubmit(d.claim_id)}
                      className="inline-flex items-center gap-1 font-semibold text-emerald-700 hover:underline"
                    >
                      <RotateCcw className="h-3 w-3" /> Resubmit Now
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Rejection Reasons & Claims Worklist */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-bold text-slate-900">Top Scheme Rejection Reasons</h3>
          <div className="space-y-2.5">
            {(data?.rejection_reasons || []).map((r: any) => (
              <div key={r.code} className="rounded-lg bg-slate-50 p-3 text-xs">
                <div className="flex justify-between font-bold text-slate-900">
                  <span>Code [{r.code}] · {r.count}x</span>
                  <span className="font-mono text-rose-700">{formatZAR(r.value_zar)}</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-600">{r.reason}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h3 className="mb-3 flex items-center justify-between text-sm font-bold text-slate-900">
            <span>Recent Switched EDI Claims</span>
            <span className="inline-flex items-center gap-1 text-[11px] font-normal text-slate-500">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" /> Clinical code edits require authorised clinician sign-off
            </span>
          </h3>
          <div className="max-h-80 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 border-b bg-white text-slate-500">
                <tr>
                  <th className="py-2">Switch Ref</th>
                  <th className="py-2">Scheme</th>
                  <th className="py-2 text-right">Submitted</th>
                  <th className="py-2 text-right">Paid</th>
                  <th className="py-2">Status / Reason</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.claims_list || []).slice(0, 20).map((cl: any) => (
                  <tr key={cl.id} className="hover:bg-slate-50">
                    <td className="py-2 font-mono text-[11px] font-semibold">{cl.switch_reference}</td>
                    <td className="py-2 font-semibold">{cl.scheme_code}</td>
                    <td className="py-2 text-right font-mono">{formatZAR(cl.submitted_amount_zar)}</td>
                    <td className="py-2 text-right font-mono text-emerald-700">{formatZAR(cl.paid_amount_zar)}</td>
                    <td className="py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          cl.status === "PAID" || cl.status === "ACCEPTED"
                            ? "bg-emerald-100 text-emerald-800"
                            : cl.status === "REJECTED"
                            ? "bg-rose-100 text-rose-700"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {cl.status}
                      </span>
                      {cl.rejection_reason && (
                        <div className="mt-0.5 max-w-xs truncate text-[10px] text-rose-600" title={cl.rejection_reason}>
                          [{cl.rejection_code}] {cl.rejection_reason}
                        </div>
                      )}
                    </td>
                    <td className="py-2 text-right">
                      {cl.status === "REJECTED" ? (
                        <button
                          onClick={() => resubmit(cl.id)}
                          className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-100"
                        >
                          <CheckCircle2 className="h-3 w-3" /> Sign & Resubmit
                        </button>
                      ) : (
                        <span className="text-[11px] text-slate-400">
                          {cl.turnaround_days ? `${cl.turnaround_days}d TAT` : "—"}
                        </span>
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
  );
}
