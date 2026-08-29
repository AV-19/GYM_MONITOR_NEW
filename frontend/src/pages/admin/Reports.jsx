import { useEffect, useState } from "react";
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from "recharts";
import { api, inr } from "@/lib/api";
import { StatCard, Skeleton } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const RANGES = [["today", "Today"], ["week", "This week"], ["month", "This month"], ["last_month", "Last month"], ["custom", "Custom"]];

export default function Reports() {
  const { gymId } = useGym();
  const [range, setRange] = useState("month");
  const [custom, setCustom] = useState({ start: "", end: "" });
  const [data, setData] = useState(null);

  const load = () => {
    if (!gymId) return;
    setData(null);
    api.get(`/admin/gyms/${gymId}/reports`, { params: { range, ...custom } }).then(({ data }) => setData(data));
  };
  useEffect(load, [gymId, range]); // eslint-disable-line

  return (
    <div className="space-y-5" data-testid="admin-reports-page">
      <div>
        <p className="overline">Insights</p>
        <h1 className="font-display text-4xl">Reports</h1>
      </div>

      <div className="flex flex-wrap items-end gap-2">
        {RANGES.map(([v, l]) => (
          <button key={v} onClick={() => setRange(v)} data-testid={`report-range-${v}`}
            className={`rounded-md border px-3 py-1.5 text-xs font-semibold uppercase ${
              range === v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{l}</button>
        ))}
        {range === "custom" && (
          <div className="flex items-end gap-2">
            <Input type="date" value={custom.start} onChange={(e) => setCustom({ ...custom, start: e.target.value })} data-testid="report-start-input" className="bg-zinc-900" />
            <Input type="date" value={custom.end} onChange={(e) => setCustom({ ...custom, end: e.target.value })} data-testid="report-end-input" className="bg-zinc-900" />
            <Button onClick={load} className="bg-[#ccff00] text-black" data-testid="report-apply-btn">Apply</Button>
          </div>
        )}
      </div>

      {!data ? <Skeleton className="h-72" /> : (
        <>
          <p className="text-xs text-zinc-500" data-testid="report-range-label">{data.range.start} → {data.range.end}</p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Fee collection" value={inr(data.collection)} tone="primary" testId="report-collection" />
            <StatCard label="Payments" value={data.payment_count} testId="report-payment-count" />
            <StatCard label="New members" value={data.new_members} testId="report-new-members" />
            <StatCard label="Pending fees" value={inr(data.pending_fees)} tone="warn" testId="report-pending-fees" />
            <StatCard label="Total members" value={data.total_members} testId="report-total-members" />
            <StatCard label="Active" value={data.active_members} tone="primary" testId="report-active-members" />
            <StatCard label="Expired" value={data.expired_members} tone="danger" testId="report-expired-members" />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="card-surface p-5">
              <p className="overline">Collection trend</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.by_day}>
                    <CartesianGrid stroke="#27272a" vertical={false} />
                    <XAxis dataKey="date" stroke="#52525b" fontSize={11} />
                    <YAxis stroke="#52525b" fontSize={11} />
                    <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #3f3f46" }} />
                    <Line type="monotone" dataKey="amount" stroke="#ccff00" strokeWidth={2} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card-surface p-5">
              <p className="overline">Revenue by plan</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.plan_revenue}>
                    <CartesianGrid stroke="#27272a" vertical={false} />
                    <XAxis dataKey="plan" stroke="#52525b" fontSize={11} />
                    <YAxis stroke="#52525b" fontSize={11} />
                    <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #3f3f46" }} />
                    <Bar dataKey="amount" fill="#22c55e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card-surface p-5">
            <p className="overline">Payment methods</p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {data.by_method.length === 0 && <p className="text-sm text-zinc-500">No payments in this range.</p>}
              {data.by_method.map((m) => (
                <div key={m.method} className="rounded-md border border-zinc-800 bg-zinc-950 p-3">
                  <p className="text-xs uppercase tracking-wider text-zinc-500">{m.method}</p>
                  <p className="font-display text-2xl text-[#ccff00]">{inr(m.amount)}</p>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
