"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle, Play, ShieldAlert, UserCheck } from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

export default function LeakageView() {
  const [data, setData] = useState<any>(null);
  const [bucket, setBucket] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [scanning, setScanning] = useState(false);
  const [selected, setSelected] = useState<any>(null);
  const [recoveryInput, setRecoveryInput] = useState("");
  const [assigneeInput, setAssigneeInput] = useState("");
  const [statusInput, setStatusInput] = useState("IN_PROGRESS");
  const [noteInput, setNoteInput] = useState("");

  async function load() {
    const qs = new URLSearchParams();
    if (bucket) qs.set("bucket", bucket);
    if (statusFilter) qs.set("status", statusFilter);
    const res = await apiFetch(`/intelligence/leakage?${qs.toString()}`);
    setData(res);
  }

  useEffect(() => {
    load();
  }, [bucket, statusFilter]);

  async function runScan() {
    setScanning(true);
    try {
      await apiFetch("/intelligence/leakage/scan", { method: "POST" });
      await load();
    } finally {
      setScanning(false);
    }
  }

  async function saveUpdate(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    await apiFetch(`/intelligence/leakage/${selected.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        status: statusInput,
        assigned_to: assigneeInput || selected.assigned_to,
        verified_recovery_zar: recoveryInput ? Number(recoveryInput) : undefined,
        note: noteInput || undefined,
      }),
    });
    setSelected(null);
    setNoteInput("");
    await load();
  }

  const s = data?.summary || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Revenue Leakage Detection & Recovery Engine
          </h1>
          <p className="text-sm text-slate-500">
            12 deterministic South African financial audit rules with zero double-counting across exposure buckets.
          </p>
        </div>
        <button
          onClick={runScan}
          disabled={scanning}
          className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {scanning ? "Scanning 12 Audit Rules..." : "Run 12-Rule Audit Scan"}
        </button>
      </div>

      {/* 4 Non-Overlapping Buckets */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-4">
          <div className="text-xs font-semibold text-rose-700">Potentially Recoverable</div>
          <div className="mt-1 font-mono text-xl font-bold text-rose-900">
            {formatZAR(s.POTENTIAL_RECOVERY)}
          </div>
          <div className="mt-1 text-[11px] text-rose-700/80">Unbilled consults, rejected & underpaid claims</div>
        </div>
        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
          <div className="text-xs font-semibold text-amber-800">Outstanding Receivables</div>
          <div className="mt-1 font-mono text-xl font-bold text-amber-900">
            {formatZAR(s.OUTSTANDING_RECEIVABLE)}
          </div>
          <div className="mt-1 text-[11px] text-amber-800/80">Overdue co-pays, shortfalls, unallocated bank</div>
        </div>
        <div className="rounded-xl border border-slate-300 bg-slate-100 p-4">
          <div className="text-xs font-semibold text-slate-700">Confirmed Losses</div>
          <div className="mt-1 font-mono text-xl font-bold text-slate-900">
            {formatZAR(s.CONFIRMED_LOSS)}
          </div>
          <div className="mt-1 text-[11px] text-slate-600">Stale &gt;120d claims, unauthorised write-offs, duplicates</div>
        </div>
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
          <div className="text-xs font-semibold text-emerald-700">Verified Revenue Recovered</div>
          <div className="mt-1 font-mono text-xl font-bold text-emerald-900">
            {formatZAR(s.VERIFIED_RECOVERED)}
          </div>
          <div className="mt-1 text-[11px] text-emerald-700">{s.open_count || 0} open exceptions in workqueue</div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <select
          value={bucket}
          onChange={(e) => setBucket(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs"
        >
          <option value="">All Exposure Buckets</option>
          <option value="POTENTIAL_RECOVERY">Potentially Recoverable</option>
          <option value="OUTSTANDING_RECEIVABLE">Outstanding Receivables</option>
          <option value="CONFIRMED_LOSS">Confirmed Losses</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="OPEN">Open</option>
          <option value="IN_PROGRESS">In Progress</option>
          <option value="RECOVERED">Recovered</option>
          <option value="RESOLVED">Resolved</option>
        </select>
      </div>

      {/* Workqueue Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-3">Ref #</th>
              <th className="px-4 py-3">Exception & Rule</th>
              <th className="px-4 py-3">Bucket</th>
              <th className="px-4 py-3">Priority</th>
              <th className="px-4 py-3 text-right">Exposure (ZAR)</th>
              <th className="px-4 py-3 text-right">Recovered</th>
              <th className="px-4 py-3">Assigned / Deadline</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data?.exceptions || []).map((ex: any) => (
              <tr key={ex.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold text-slate-800">{ex.ref_number}</td>
                <td className="px-4 py-3">
                  <div className="font-semibold text-slate-900">{ex.title}</div>
                  <div className="mt-0.5 text-[11px] text-slate-500">{ex.reason}</div>
                  {ex.requires_clinical_approval && (
                    <span className="mt-1 inline-flex items-center gap-1 rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-semibold text-purple-800">
                      <UserCheck className="h-3 w-3" /> Clinician Sign-Off Required for Code Change
                    </span>
                  )}
                </td>
                <td className="px-4 py-3">
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-700">
                    {ex.exposure_bucket}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      ex.priority === "CRITICAL"
                        ? "bg-rose-100 text-rose-700"
                        : ex.priority === "HIGH"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {ex.priority}
                  </span>
                </td>
                <td className="px-4 py-3 text-right font-mono font-bold text-slate-900">
                  {formatZAR(ex.financial_value_zar)}
                </td>
                <td className="px-4 py-3 text-right font-mono text-emerald-700">
                  {formatZAR(ex.verified_recovery_zar)}
                </td>
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-700">{ex.assigned_to}</div>
                  <div className="text-[11px] text-slate-500">Due {ex.resolution_deadline}</div>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      ex.status === "RECOVERED" || ex.status === "RESOLVED"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-blue-100 text-blue-800"
                    }`}
                  >
                    {ex.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <button
                    onClick={() => {
                      setSelected(ex);
                      setAssigneeInput(ex.assigned_to);
                      setStatusInput(ex.status === "OPEN" ? "RECOVERED" : ex.status);
                      setRecoveryInput(String(ex.financial_value_zar));
                    }}
                    className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    Work Case
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Case Resolution Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-5 w-5 text-rose-600" />
                <h3 className="text-base font-bold text-slate-900">
                  {selected.ref_number} — {selected.title}
                </h3>
              </div>
              <button onClick={() => setSelected(null)} className="text-xs text-slate-500 hover:text-slate-900">
                Close
              </button>
            </div>
            <p className="mt-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
              <strong>Recommended Action:</strong> {selected.recommended_action}
            </p>
            <form onSubmit={saveUpdate} className="mt-4 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600">Status</label>
                  <select
                    value={statusInput}
                    onChange={(e) => setStatusInput(e.target.value)}
                    className="mt-1 w-full rounded-lg border px-2.5 py-1.5 text-xs"
                  >
                    <option value="OPEN">OPEN</option>
                    <option value="IN_PROGRESS">IN_PROGRESS</option>
                    <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
                    <option value="RECOVERED">RECOVERED</option>
                    <option value="RESOLVED">RESOLVED</option>
                    <option value="WRITTEN_OFF">WRITTEN_OFF</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600">Verified Recovery (ZAR)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={recoveryInput}
                    onChange={(e) => setRecoveryInput(e.target.value)}
                    className="mt-1 w-full rounded-lg border px-2.5 py-1.5 text-xs font-mono"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Assigned Staff Member</label>
                <input
                  value={assigneeInput}
                  onChange={(e) => setAssigneeInput(e.target.value)}
                  className="mt-1 w-full rounded-lg border px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Audit Note</label>
                <textarea
                  rows={2}
                  value={noteInput}
                  onChange={(e) => setNoteInput(e.target.value)}
                  placeholder="Document recovery action, resubmission ref, or clinician approval..."
                  className="mt-1 w-full rounded-lg border px-2.5 py-1.5 text-xs"
                />
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5">
                <div className="text-[11px] font-bold text-slate-600">Audit History</div>
                <ul className="mt-1 max-h-24 space-y-1 overflow-y-auto text-[11px] text-slate-600">
                  {(selected.audit_history || []).map((h: any, i: number) => (
                    <li key={i}>
                      <strong>{h.actor}</strong> ({h.action}): {h.note}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="rounded-lg border px-3 py-1.5 text-xs font-medium text-slate-600"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <CheckCircle className="h-3.5 w-3.5" /> Save & Append Audit Trail
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
