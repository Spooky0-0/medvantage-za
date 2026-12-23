"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, Banknote, Boxes, Shield } from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

export default function InventoryProfitView({ initialSub }: { initialSub?: "INVENTORY" | "PROFITABILITY" }) {
  const [sub, setSub] = useState<"INVENTORY" | "PROFITABILITY">(initialSub || "INVENTORY");
  const [inv, setInv] = useState<any>(null);
  const [prof, setProf] = useState<any>(null);

  useEffect(() => {
    if (initialSub) setSub(initialSub);
  }, [initialSub]);

  useEffect(() => {
    Promise.all([apiFetch("/intelligence/inventory"), apiFetch("/intelligence/profitability")]).then(
      ([i, p]) => {
        setInv(i);
        setProf(p);
      }
    );
  }, []);

  const ik = inv?.kpis || {};
  const acf = prof?.accounting_vs_cashflow || {};
  const be = prof?.breakeven || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {sub === "INVENTORY"
              ? "Inventory, Dispensary & Procedure Costing Intelligence"
              : "Practice Profitability, Break-Even & Cash Flow Intelligence"}
          </h1>
          <p className="text-sm text-slate-500">
            {sub === "INVENTORY"
              ? "NAPPI stock valuation, expiry & wastage in ZAR, supplier price comparisons & actual BOM procedure margins."
              : "Strict separation between Accrual Accounting Profit and Bank Cash Flow, plus Break-Even, Budgets & Locum Splits."}
          </p>
        </div>
        <div className="flex rounded-lg border bg-white p-1">
          <button onClick={() => setSub("INVENTORY")} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${sub === "INVENTORY" ? "bg-slate-900 text-white" : "text-slate-600"}`}>
            Inventory & Costing
          </button>
          <button onClick={() => setSub("PROFITABILITY")} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${sub === "PROFITABILITY" ? "bg-slate-900 text-white" : "text-slate-600"}`}>
            Profitability & Cash Flow
          </button>
        </div>
      </div>

      {sub === "INVENTORY" ? (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-[11px] text-slate-500">Inventory Valuation</div>
              <div className="mt-1 font-mono text-lg font-bold text-slate-900">{formatZAR(ik.total_valuation_zar)}</div>
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 shadow-sm">
              <div className="text-[11px] font-semibold text-amber-800">Expiring (&lt;60d)</div>
              <div className="mt-1 font-mono text-lg font-bold text-amber-900">{formatZAR(ik.expiring_soon_60d_zar)}</div>
            </div>
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 shadow-sm">
              <div className="text-[11px] font-semibold text-rose-700">Stock Wastage</div>
              <div className="mt-1 font-mono text-lg font-bold text-rose-900">{formatZAR(ik.total_wastage_zar)}</div>
            </div>
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-[11px] text-slate-500">Reorder Alerts</div>
              <div className="mt-1 text-xl font-bold text-rose-600">{ik.reorder_alerts_count || 0} SKUs</div>
            </div>
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-[11px] text-slate-500">Slow-Moving Capital</div>
              <div className="mt-1 font-mono text-lg font-bold text-slate-800">{formatZAR(ik.slow_moving_capital_zar)}</div>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 shadow-sm">
              <div className="text-[11px] font-semibold text-emerald-800">Supplier Savings</div>
              <div className="mt-1 font-mono text-lg font-bold text-emerald-900">{formatZAR(ik.potential_supplier_savings_zar)}</div>
            </div>
          </div>

          {/* True Procedure Profitability */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Boxes className="h-4 w-4 text-emerald-600" /> True Procedure Profitability (Tariff Revenue minus Actual BOM Consumables)
            </h2>
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-3 py-2">Tariff</th>
                  <th className="px-3 py-2">Procedure</th>
                  <th className="px-3 py-2">BOM Consumables</th>
                  <th className="px-3 py-2 text-right">Revenue</th>
                  <th className="px-3 py-2 text-right">Consumable Cost</th>
                  <th className="px-3 py-2 text-right">Gross Profit</th>
                  <th className="px-3 py-2 text-right">Margin %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(inv?.procedure_profitability || []).map((p: any) => (
                  <tr key={p.tariff_code}>
                    <td className="px-3 py-2.5 font-mono font-bold">{p.tariff_code}</td>
                    <td className="px-3 py-2.5 font-medium text-slate-900">{p.procedure_name}</td>
                    <td className="px-3 py-2.5 text-[11px] text-slate-500">{(p.consumables || []).join(", ")}</td>
                    <td className="px-3 py-2.5 text-right font-mono">{formatZAR(p.revenue_zar)}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-rose-700">{formatZAR(p.consumable_cost_zar)}</td>
                    <td className="px-3 py-2.5 text-right font-mono font-semibold text-emerald-700">{formatZAR(p.gross_profit_zar)}</td>
                    <td className="px-3 py-2.5 text-right">
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${p.margin_pct < 65 ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800"}`}>
                        {p.margin_pct}%
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Expiring Batches */}
            <div className="rounded-xl border border-amber-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-amber-900">
                <AlertCircle className="h-4 w-4" /> Near-Expiry Batches (&lt;60d)
              </h3>
              <div className="space-y-2.5 text-xs">
                {(inv?.expiring_batches || []).map((b: any) => (
                  <div key={b.batch_id} className="rounded-lg bg-amber-50 p-3">
                    <div className="font-bold text-slate-900">{b.item_name}</div>
                    <div className="mt-0.5 text-[11px] text-slate-600">
                      Batch {b.batch_number} · Exp {b.expiry_date} ({b.days_to_expiry}d)
                    </div>
                    <div className="mt-1 font-mono font-bold text-amber-900">
                      Qty {b.quantity} · At Risk: {formatZAR(b.value_at_risk_zar)}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Supplier Price Comparison */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">Supplier Price Comparison Savings</h3>
              <div className="space-y-2.5 text-xs">
                {(inv?.supplier_comparisons || []).map((s: any, i: number) => (
                  <div key={i} className="rounded-lg bg-slate-50 p-3">
                    <div className="font-semibold text-slate-900">{s.item_name}</div>
                    <div className="mt-0.5 text-[11px] text-slate-600">
                      {s.current_supplier} ({formatZAR(s.current_price_zar)}) → <strong className="text-emerald-700">{s.alt_supplier} ({formatZAR(s.alt_price_zar)})</strong>
                    </div>
                    <div className="mt-1 font-mono text-[11px] font-bold text-emerald-700">
                      Save {formatZAR(s.annualised_saving_zar)} / yr
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Controlled S5/S6 Register */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
                <Shield className="h-4 w-4 text-purple-600" /> SAPC Schedule 5 & 6 Register
              </h3>
              <div className="space-y-2.5 text-xs">
                {(inv?.controlled_s5_s6_register || []).map((c: any) => (
                  <div key={c.sku} className="rounded-lg border border-purple-100 bg-purple-50/50 p-3">
                    <div className="flex justify-between font-bold text-slate-900">
                      <span>{c.name}</span>
                      <span className="rounded bg-purple-700 px-1.5 py-0.5 text-[10px] text-white">{c.schedule}</span>
                    </div>
                    <div className="mt-1 text-[11px] text-slate-600">
                      NAPPI: {c.nappi_code} · Safe: {c.storage_location} · Balance: <strong>{c.balance_on_hand}</strong>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      ) : (
        <>
          {/* Accrual Accounting Profit vs Cash Flow Distinction */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="text-xs font-bold uppercase text-slate-500">Accrual Accounting Profitability</div>
              <div className="mt-3 space-y-2 text-xs">
                <div className="flex justify-between"><span>Accrual Revenue Billed</span><strong className="font-mono">{formatZAR(acf.accrual_revenue_zar)}</strong></div>
                <div className="flex justify-between text-rose-700"><span>Direct Consumable Costs</span><strong className="font-mono">- {formatZAR(acf.direct_treatment_costs_zar)}</strong></div>
                <div className="flex justify-between border-t pt-2"><span>Gross Profit ({acf.gross_margin_pct}%)</span><strong className="font-mono text-emerald-700">{formatZAR(acf.gross_profit_zar)}</strong></div>
                <div className="flex justify-between text-rose-700"><span>Operating Expenditure</span><strong className="font-mono">- {formatZAR(acf.total_opex_zar)}</strong></div>
                <div className="flex justify-between border-t pt-2 text-sm font-bold"><span>Net Operating Profit ({acf.net_margin_pct}%)</span><span className="font-mono text-emerald-700">{formatZAR(acf.net_operating_profit_zar)}</span></div>
              </div>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-5 shadow-sm">
              <div className="flex items-center gap-2 text-xs font-bold uppercase text-emerald-800">
                <Banknote className="h-4 w-4" /> Actual Bank Cash Flow (Distinct from Profit)
              </div>
              <div className="mt-3 space-y-2 text-xs">
                <div className="flex justify-between"><span>Cash Inflows Collected</span><strong className="font-mono text-emerald-800">{formatZAR(acf.cash_inflows_zar)}</strong></div>
                <div className="flex justify-between text-rose-700"><span>Paid Cash Operating Outflows</span><strong className="font-mono">- {formatZAR(acf.cash_outflows_zar)}</strong></div>
                <div className="flex justify-between border-t pt-2 text-sm font-bold"><span>Net Cash Flow</span><span className="font-mono text-slate-900">{formatZAR(acf.net_cash_flow_zar)}</span></div>
                <div className="mt-2 rounded-lg bg-white p-2.5 text-[11px] text-slate-700">
                  <strong>Profit vs Cash Gap:</strong>{" "}
                  <span className="font-mono font-bold text-amber-800">{formatZAR(acf.profit_vs_cash_gap_zar)}</span>{" "}
                  currently tied up in open medical aid & patient debtors.
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="text-xs font-bold uppercase text-slate-500">Break-Even & Accounting Sync</div>
              <div className="mt-3 space-y-2 text-xs">
                <div className="flex justify-between"><span>Monthly Fixed Overheads</span><strong className="font-mono">{formatZAR(be.monthly_fixed_costs_zar)}</strong></div>
                <div className="flex justify-between"><span>Contribution Margin</span><strong>{be.contribution_margin_pct}%</strong></div>
                <div className="flex justify-between border-t pt-2 text-sm font-bold"><span>Monthly Break-Even Revenue</span><span className="font-mono text-blue-700">{formatZAR(be.monthly_breakeven_revenue_zar)}</span></div>
                <div className="text-[11px] text-slate-500">Approx. <strong>{be.monthly_breakeven_consultations}</strong> consultations / month required to break even.</div>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {(prof?.accounting_integrations || []).map((a: any) => (
                  <span key={a.platform} className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-semibold text-slate-700">
                    {a.platform} · Ready
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-900">Budget vs Actual Performance (Monthly)</h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={prof?.budget_vs_actual || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => formatZAR(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="actual_revenue_zar" name="Actual Revenue" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="budget_revenue_zar" name="Budget Revenue" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-900">90-Day Cash Flow Forecast (ZAR)</h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={prof?.cash_flow_forecast_90d || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: any) => formatZAR(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="projected_inflows_zar" name="Inflows" stroke="#10b981" strokeWidth={2} />
                    <Line type="monotone" dataKey="projected_outflows_zar" name="Outflows" stroke="#f43f5e" strokeWidth={2} />
                    <Line type="monotone" dataKey="closing_cash_balance_zar" name="Closing Cash" stroke="#0f172a" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Locum / Partner Fee-Split Engine */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-bold text-slate-900">
              Practitioner, Partner & Locum Remittance Fee-Split Schedule
            </h2>
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-3 py-2">Practitioner</th>
                  <th className="px-3 py-2">Split Contract</th>
                  <th className="px-3 py-2 text-right">Billed</th>
                  <th className="px-3 py-2 text-right">Collected</th>
                  <th className="px-3 py-2 text-right">Consumables</th>
                  <th className="px-3 py-2 text-right">Provider Payout</th>
                  <th className="px-3 py-2 text-right">Practice Retained</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(prof?.locum_fee_splits || []).map((l: any) => (
                  <tr key={l.provider_id}>
                    <td className="px-3 py-2.5 font-semibold text-slate-900">{l.provider_name}</td>
                    <td className="px-3 py-2.5 text-slate-600">{l.commission_rate_pct}% of {l.commission_basis}</td>
                    <td className="px-3 py-2.5 text-right font-mono">{formatZAR(l.billed_zar)}</td>
                    <td className="px-3 py-2.5 text-right font-mono">{formatZAR(l.collected_zar)}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-rose-700">- {formatZAR(l.consumables_deducted_zar)}</td>
                    <td className="px-3 py-2.5 text-right font-mono font-bold text-blue-700">{formatZAR(l.provider_payout_zar)}</td>
                    <td className="px-3 py-2.5 text-right font-mono font-bold text-emerald-700">{formatZAR(l.practice_retained_zar)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
