"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle, Link2, Landmark, MessageSquare } from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

export default function DebtorsView() {
  const [data, setData] = useState<any>(null);
  const [toast, setToast] = useState("");

  async function load() {
    setData(await apiFetch("/intelligence/debtors"));
  }

  useEffect(() => {
    load();
  }, []);

  async function sendReminder(invoiceId: string, actionType: string) {
    const res = await apiFetch("/intelligence/debtors/followups", {
      method: "POST",
      body: JSON.stringify({
        invoice_id: invoiceId,
        action_type: actionType,
        channel: "WHATSAPP",
        arrangement_monthly_zar: actionType === "ARRANGEMENT" ? 500 : null,
        notes:
          actionType === "ARRANGEMENT"
            ? "R500/month authorised payment arrangement activated."
            : "Authorised WhatsApp statement + PayShap/Yoco payment link dispatched.",
      }),
    });
    setToast(
      `Action logged (${res.status})${res.payment_link_url ? ` · Link: ${res.payment_link_url}` : ""}`
    );
    await load();
  }

  async function reconcileBank(id: string) {
    await apiFetch(`/intelligence/debtors/bank/${id}/reconcile`, { method: "POST" });
    setToast("Bank transaction reconciled and matched.");
    await load();
  }

  const sb = data?.summary_buckets || {};
  const segments = data?.segments || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          Debtor Management, Collections & Bank Reconciliation
        </h1>
        <p className="text-sm text-slate-500">
          Full 0–180+ days age analysis segmented by Medical Aid, Patient, Co-Payments & Corporate/COIDA.
        </p>
      </div>

      {toast && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {toast}
        </div>
      )}

      {/* Age Buckets Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {[
          ["Current (0-30d)", sb.current, "text-slate-900"],
          ["30 Days", sb.d30, "text-slate-800"],
          ["60 Days", sb.d60, "text-amber-700"],
          ["90 Days", sb.d90, "text-orange-700"],
          ["120 Days", sb.d120, "text-rose-700"],
          ["180+ Days", sb.d180_plus, "text-rose-900"],
          ["Total AR", sb.total, "text-emerald-800"],
        ].map(([lbl, val, cls]: any) => (
          <div key={lbl} className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
            <div className="text-[11px] font-semibold text-slate-500">{lbl}</div>
            <div className={`mt-1 font-mono text-base font-bold ${cls}`}>{formatZAR(val)}</div>
          </div>
        ))}
      </div>

      {/* Segmented Age Analysis Matrix */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-bold text-slate-900">
          Age Analysis by Debtor Segment (ZAR)
        </h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b bg-slate-50 text-slate-600">
            <tr>
              <th className="px-3 py-2">Debtor Segment</th>
              <th className="px-3 py-2 text-right">Current</th>
              <th className="px-3 py-2 text-right">30d</th>
              <th className="px-3 py-2 text-right">60d</th>
              <th className="px-3 py-2 text-right">90d</th>
              <th className="px-3 py-2 text-right">120d</th>
              <th className="px-3 py-2 text-right">180+d</th>
              <th className="px-3 py-2 text-right">Total</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {Object.entries(segments).map(([segKey, row]: [string, any]) => (
              <tr key={segKey}>
                <td className="px-3 py-2.5 font-semibold text-slate-800">{segKey.replace("_", " ")}</td>
                <td className="px-3 py-2.5 text-right font-mono">{formatZAR(row.current)}</td>
                <td className="px-3 py-2.5 text-right font-mono">{formatZAR(row.d30)}</td>
                <td className="px-3 py-2.5 text-right font-mono">{formatZAR(row.d60)}</td>
                <td className="px-3 py-2.5 text-right font-mono">{formatZAR(row.d90)}</td>
                <td className="px-3 py-2.5 text-right font-mono text-rose-700">{formatZAR(row.d120)}</td>
                <td className="px-3 py-2.5 text-right font-mono text-rose-800">{formatZAR(row.d180_plus)}</td>
                <td className="px-3 py-2.5 text-right font-mono font-bold text-slate-900">{formatZAR(row.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Active Debtor Lifecycle & Collections Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-900">
            Outstanding Accounts & Collection Lifecycle ({(data?.debtor_accounts || []).length})
          </h2>
          <span className="text-xs text-slate-500">
            Bad Debt Written Off: <strong className="font-mono text-rose-700">{formatZAR(data?.bad_debt_written_off_zar)}</strong> · Active Arrangements: <strong>{data?.active_arrangements_count || 0}</strong>
          </span>
        </div>
        <div className="max-h-96 overflow-y-auto">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 border-b bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Invoice / Date</th>
                <th className="px-3 py-2">Patient</th>
                <th className="px-3 py-2">Type / Scheme</th>
                <th className="px-3 py-2 text-right">Age</th>
                <th className="px-3 py-2 text-right">MedAid Due</th>
                <th className="px-3 py-2 text-right">Patient Due</th>
                <th className="px-3 py-2">Lifecycle</th>
                <th className="px-3 py-2 text-right">Collection Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.debtor_accounts || []).slice(0, 30).map((a: any) => (
                <tr key={a.invoice_id} className="hover:bg-slate-50">
                  <td className="px-3 py-2.5">
                    <div className="font-mono font-semibold text-slate-900">{a.invoice_number}</div>
                    <div className="text-[10px] text-slate-500">{a.service_date}</div>
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="font-medium text-slate-800">{a.patient_name}</div>
                    <div className="text-[10px] text-slate-500">{a.phone_mobile}</div>
                  </td>
                  <td className="px-3 py-2.5">
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold">
                      {a.scheme_code || a.account_type}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono">{a.age_days}d</td>
                  <td className="px-3 py-2.5 text-right font-mono text-blue-700">{formatZAR(a.medical_aid_balance_zar)}</td>
                  <td className="px-3 py-2.5 text-right font-mono font-semibold text-amber-800">{formatZAR(a.patient_balance_zar)}</td>
                  <td className="px-3 py-2.5">
                    <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                      {a.lifecycle_status}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    <div className="inline-flex gap-1.5">
                      <button
                        onClick={() => sendReminder(a.invoice_id, "PAYMENT_LINK")}
                        className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-[10px] font-semibold text-emerald-800 hover:bg-emerald-100"
                      >
                        <Link2 className="h-3 w-3" /> Pay Link
                      </button>
                      <button
                        onClick={() => sendReminder(a.invoice_id, "ARRANGEMENT")}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[10px] font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <MessageSquare className="h-3 w-3" /> Arrange
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bank Statement Reconciliation */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Landmark className="h-4 w-4 text-slate-700" /> Bank Statement Reconciliation
          </h2>
          <span className="text-xs text-rose-700 font-semibold">
            Unreconciled Variance: {formatZAR(data?.bank_reconciliation?.unreconciled_value_zar)}
          </span>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b text-slate-500">
            <tr>
              <th className="py-2">Date</th>
              <th className="py-2">Bank Description</th>
              <th className="py-2">Reference</th>
              <th className="py-2 text-right">Amount</th>
              <th className="py-2">Status</th>
              <th className="py-2 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data?.bank_reconciliation?.transactions || []).map((t: any) => (
              <tr key={t.id}>
                <td className="py-2">{t.txn_date}</td>
                <td className="py-2 font-medium text-slate-800">{t.description}</td>
                <td className="py-2 font-mono">{t.reference}</td>
                <td className="py-2 text-right font-mono font-semibold">{formatZAR(t.amount_zar)}</td>
                <td className="py-2">
                  <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${t.status === "MATCHED" ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-700"}`}>
                    {t.status}
                  </span>
                </td>
                <td className="py-2 text-right">
                  {t.status !== "MATCHED" && (
                    <button
                      onClick={() => reconcileBank(t.id)}
                      className="inline-flex items-center gap-1 rounded bg-slate-900 px-2.5 py-1 text-[10px] font-semibold text-white hover:bg-slate-800"
                    >
                      <CheckCircle className="h-3 w-3" /> Reconcile
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
