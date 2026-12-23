"use client";

import React, { useEffect, useState } from "react";
import { Calendar, Clock, Users } from "lucide-react";
import { apiFetch, formatZAR } from "@/lib/api";

const KANBAN_COLS = ["BOOKED", "CONFIRMED", "ARRIVED", "TRIAGE", "IN_CONSULT", "BILLING", "DEPARTED"];

export default function CapacityDiaryView() {
  const [subTab, setSubTab] = useState<"CAPACITY" | "WAITING_ROOM">("CAPACITY");
  const [cap, setCap] = useState<any>(null);
  const [todayAppts, setTodayAppts] = useState<any[]>([]);

  async function load() {
    const [c, a] = await Promise.all([
      apiFetch("/intelligence/capacity"),
      apiFetch("/appointments?today_only=true"),
    ]);
    setCap(c);
    setTodayAppts(a);
  }

  useEffect(() => {
    load();
  }, []);

  async function advanceStatus(appt: any) {
    const idx = KANBAN_COLS.indexOf(appt.status);
    const next = KANBAN_COLS[(idx + 1) % KANBAN_COLS.length];
    await apiFetch(`/appointments/${appt.id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: next }),
    });
    await load();
  }

  const k = cap?.kpis || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Appointment Diary, Waiting Room & Capacity Intelligence
          </h1>
          <p className="text-sm text-slate-500">
            Optimise chair/room utilisation, recover no-show losses & manage live patient flow.
          </p>
        </div>
        <div className="flex rounded-lg border bg-white p-1">
          <button
            onClick={() => setSubTab("CAPACITY")}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold ${subTab === "CAPACITY" ? "bg-slate-900 text-white" : "text-slate-600"}`}
          >
            Capacity Intelligence
          </button>
          <button
            onClick={() => setSubTab("WAITING_ROOM")}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold ${subTab === "WAITING_ROOM" ? "bg-slate-900 text-white" : "text-slate-600"}`}
          >
            Live Waiting Room Kanban ({todayAppts.length})
          </button>
        </div>
      </div>

      {subTab === "WAITING_ROOM" ? (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4 lg:grid-cols-7">
          {KANBAN_COLS.map((col) => {
            const items = todayAppts.filter((a) => a.status === col);
            return (
              <div key={col} className="rounded-xl border border-slate-200 bg-slate-100/70 p-3">
                <div className="mb-2 flex items-center justify-between text-[11px] font-bold text-slate-700">
                  <span>{col.replace("_", " ")}</span>
                  <span className="rounded-full bg-white px-2 py-0.5">{items.length}</span>
                </div>
                <div className="space-y-2">
                  {items.map((a) => (
                    <div key={a.id} className="rounded-lg border border-slate-200 bg-white p-2.5 shadow-sm">
                      <div className="text-xs font-bold text-slate-900">{a.patient_name}</div>
                      <div className="text-[10px] text-slate-500">{a.provider_name}</div>
                      <div className="mt-1 flex items-center justify-between text-[10px] text-slate-600">
                        <span>{a.room_name}</span>
                        <span className="font-mono font-semibold">{formatZAR(a.estimated_value_zar)}</span>
                      </div>
                      {col !== "DEPARTED" && (
                        <button
                          onClick={() => advanceStatus(a)}
                          className="mt-2 w-full rounded bg-emerald-600 py-1 text-[10px] font-semibold text-white hover:bg-emerald-700"
                        >
                          Advance Stage →
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">No-Show Rate</div>
              <div className="mt-1 text-2xl font-bold text-rose-700">{k.no_show_rate_pct || 0}%</div>
              <div className="text-[11px] text-slate-500">{k.no_show_count || 0} missed appointments</div>
            </div>
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Cancellation Rate</div>
              <div className="mt-1 text-2xl font-bold text-amber-700">{k.cancellation_rate_pct || 0}%</div>
              <div className="text-[11px] text-slate-500">{k.cancellation_count || 0} cancelled slots</div>
            </div>
            <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-4 shadow-sm">
              <div className="text-xs font-semibold text-rose-700">Est. Revenue Lost</div>
              <div className="mt-1 font-mono text-xl font-bold text-rose-900">{formatZAR(k.estimated_lost_revenue_zar)}</div>
              <div className="text-[11px] text-rose-700/80">Unfilled no-shows & cancels</div>
            </div>
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Revenue / Consult Hour</div>
              <div className="mt-1 font-mono text-xl font-bold text-emerald-700">{formatZAR(k.revenue_per_consult_hour_zar)}</div>
              <div className="text-[11px] text-slate-500">Avg duration: {k.avg_consult_duration_mins || 0} min</div>
            </div>
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs text-slate-500">Clinical Recall Volume</div>
              <div className="mt-1 text-2xl font-bold text-indigo-700">{k.recall_appointments_count || 0}</div>
              <div className="text-[11px] text-slate-500">Chronic & preventive recalls</div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Day x Time-block Utilisation Heatmap */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-1 flex items-center gap-2 text-sm font-bold text-slate-900">
                <Clock className="h-4 w-4 text-emerald-600" /> Peak & Quiet Operating Period Heatmap (%)
              </h2>
              <p className="mb-4 text-xs text-slate-500">
                Identifies under-utilised windows (e.g., Friday afternoons) for targeted recall campaigns.
              </p>
              <table className="w-full text-center text-xs">
                <thead>
                  <tr className="text-slate-500">
                    <th className="py-2 text-left">Day</th>
                    <th className="py-2">Morning (08-11)</th>
                    <th className="py-2">Midday (11-14)</th>
                    <th className="py-2">Afternoon (14-17)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(cap?.heatmap || []).map((r: any) => (
                    <tr key={r.day}>
                      <td className="py-2.5 text-left font-bold text-slate-800">{r.day}</td>
                      {["Morning (08-11)", "Midday (11-14)", "Afternoon (14-17)"].map((blk) => {
                        const v = r[blk] || 0;
                        const cls =
                          v >= 70
                            ? "bg-emerald-600 text-white"
                            : v >= 45
                            ? "bg-emerald-100 text-emerald-900"
                            : "bg-rose-100 text-rose-800";
                        return (
                          <td key={blk} className="p-1.5">
                            <div className={`rounded-lg py-2 font-mono font-bold ${cls}`}>{v}%</div>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* 7-Day Demand Forecast */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
                <Calendar className="h-4 w-4 text-blue-600" /> 7-Day Forward Demand Forecast
              </h2>
              <table className="w-full text-left text-xs">
                <thead className="border-b text-slate-500">
                  <tr>
                    <th className="py-2">Date</th>
                    <th className="py-2">Day</th>
                    <th className="py-2 text-right">Predicted Appts</th>
                    <th className="py-2 text-right">Projected Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(cap?.demand_forecast_7d || []).map((f: any) => (
                    <tr key={f.date}>
                      <td className="py-2 font-mono">{f.date}</td>
                      <td className="py-2 font-semibold">{f.day}</td>
                      <td className="py-2 text-right font-bold">{f.predicted_appointments}</td>
                      <td className="py-2 text-right font-mono text-emerald-700">{formatZAR(f.projected_revenue_zar)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Practitioner Utilisation & Revenue/Hour */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Users className="h-4 w-4 text-slate-700" /> Practitioner Utilisation & Revenue per Consultation Hour
            </h2>
            <table className="w-full text-left text-xs">
              <thead className="border-b text-slate-500">
                <tr>
                  <th className="py-2">Practitioner</th>
                  <th className="py-2">Branch</th>
                  <th className="py-2">Specialty</th>
                  <th className="py-2 text-right">Completed / Booked</th>
                  <th className="py-2 text-right">No-Shows</th>
                  <th className="py-2 text-right">Utilisation %</th>
                  <th className="py-2 text-right">Revenue / Hour</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(cap?.by_provider || []).map((p: any) => (
                  <tr key={p.provider_id}>
                    <td className="py-2.5 font-semibold text-slate-900">{p.provider_name}</td>
                    <td className="py-2.5 text-slate-600">{p.branch_name}</td>
                    <td className="py-2.5 font-mono text-[11px]">{p.specialty}</td>
                    <td className="py-2.5 text-right">{p.completed} / {p.total_booked}</td>
                    <td className="py-2.5 text-right text-rose-600">{p.no_shows}</td>
                    <td className="py-2.5 text-right font-bold">{p.utilisation_pct}%</td>
                    <td className="py-2.5 text-right font-mono font-bold text-emerald-700">{formatZAR(p.revenue_per_hour_zar)}</td>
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
