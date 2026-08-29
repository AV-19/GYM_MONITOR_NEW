import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Users, UserCheck, UserX, Wallet, TrendingUp, AlertTriangle, CalendarClock, Inbox } from "lucide-react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, CartesianGrid,
} from "recharts";
import { api, inr, fmtDate } from "@/lib/api";
import { StatCard, Skeleton, StatusBadge, Empty } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import { Button } from "@/components/ui/button";

const COLORS = ["#ccff00", "#22c55e", "#f59e0b", "#3b82f6", "#ef4444"];

export default function Dashboard() {
  const { gymId } = useGym();
  const [stats, setStats] = useState(null);

  useEffect(() => {
    if (!gymId) return;
    setStats(null);
    api.get(`/admin/gyms/${gymId}/stats`).then(({ data }) => setStats(data));
  }, [gymId]);

  if (!gymId)
    return <Empty icon={Inbox} title="No gym yet" subtitle="Create your gym profile to start managing members."
      testId="admin-no-gym" action={<Link to="/admin/gym"><Button className="bg-[#ccff00] text-black">Create gym profile</Button></Link>} />;

  if (!stats)
    return <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[1, 2, 3, 4, 5, 6, 7, 8].map((i) => <Skeleton key={i} className="h-28" />)}</div>;

  return (
    <div className="space-y-6" data-testid="admin-dashboard">
      <div>
        <p className="overline">Overview</p>
        <h1 className="font-display text-4xl sm:text-5xl">Dashboard</h1>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Members" value={stats.total_members} icon={Users} testId="stat-total-members" />
        <StatCard label="Active" value={stats.active_members} tone="primary" icon={UserCheck} testId="stat-active-members" />
        <StatCard label="Expired" value={stats.expired_members} tone="danger" icon={UserX} testId="stat-expired-members" />
        <StatCard label="Fees Due" value={stats.fees_due_count} sub={inr(stats.fees_due_amount)} tone="warn" icon={AlertTriangle} testId="stat-fees-due" />
        <StatCard label="Fees Collected" value={inr(stats.fees_collected)} icon={Wallet} testId="stat-fees-collected" />
        <StatCard label="This Month" value={inr(stats.fees_this_month)} tone="primary" icon={TrendingUp} testId="stat-fees-month" />
        <StatCard label="New Requests" value={stats.pending_requests} icon={Inbox} testId="stat-pending-requests" />
        <StatCard label="Expiring Soon" value={stats.expiring_count} tone="warn" icon={CalendarClock} testId="stat-expiring" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card-surface p-5" data-testid="alert-expiring">
          <p className="overline">Expiring soon</p>
          <p className="mt-1 font-display text-2xl text-amber-400">
            {stats.expiring_count} memberships expire within {stats.gym.reminder_days} days.
          </p>
          <div className="mt-3 space-y-2">
            {stats.expiring_members.length === 0 && <p className="text-sm text-zinc-500">Nothing expiring right now.</p>}
            {stats.expiring_members.map((m) => (
              <div key={m.membership_id} className="flex items-center justify-between rounded-md border border-zinc-800 bg-zinc-950 p-2.5 text-sm">
                <span>{m.member_name} <span className="text-zinc-500">· {m.plan_name}</span></span>
                <span className="text-amber-400">{m.days_remaining}d left</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card-surface p-5" data-testid="alert-dues">
          <p className="overline">Fee due</p>
          <p className="mt-1 font-display text-2xl text-orange-400">{stats.fees_due_count} members have pending fees.</p>
          <div className="mt-3 space-y-2">
            {stats.due_members.length === 0 && <p className="text-sm text-zinc-500">All fees are collected.</p>}
            {stats.due_members.map((m) => (
              <div key={m.membership_id} className="flex items-center justify-between rounded-md border border-zinc-800 bg-zinc-950 p-2.5 text-sm">
                <span>{m.member_name} <span className="text-zinc-500">· due {fmtDate(m.next_due_date)}</span></span>
                <StatusBadge status={m.payment_status} />
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card-surface p-5">
          <p className="overline">Monthly collection</p>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats.monthly_revenue}>
                <CartesianGrid stroke="#27272a" vertical={false} />
                <XAxis dataKey="month" stroke="#52525b" fontSize={12} />
                <YAxis stroke="#52525b" fontSize={12} />
                <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #3f3f46", color: "#fff" }} />
                <Bar dataKey="amount" fill="#ccff00" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card-surface p-5">
          <p className="overline">Plan performance</p>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={stats.plan_performance} dataKey="members" nameKey="plan" outerRadius={90} label>
                  {stats.plan_performance.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                </Pie>
                <Tooltip contentStyle={{ background: "#18181b", border: "1px solid #3f3f46" }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
