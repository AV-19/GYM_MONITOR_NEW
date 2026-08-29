import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Dumbbell, Phone, CalendarClock, AlertTriangle } from "lucide-react";
import { api, inr, fmtDate } from "@/lib/api";
import { Skeleton, Empty, StatusBadge } from "@/components/Common";
import { Button } from "@/components/ui/button";

const Card = ({ m }) => (
  <div className="rounded-md border border-zinc-700 bg-gradient-to-br from-zinc-800 to-zinc-950 p-5" data-testid="membership-card">
    <div className="flex items-start justify-between">
      <div>
        <p className="overline">{m.gym?.name}</p>
        <p className="font-display text-3xl leading-none" data-testid="membership-member-name">{m.member_name}</p>
      </div>
      <StatusBadge status={m.display_status} testId="membership-status-badge" />
    </div>
    <div className="mt-5 grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
      {[
        ["Membership ID", m.member_code],
        ["Plan", m.plan_name],
        ["Start", fmtDate(m.start_date)],
        ["Expiry", fmtDate(m.expiry_date)],
        ["Fee", inr(m.fee)],
        ["Payment", m.payment_status.toUpperCase()],
        ["Next due", fmtDate(m.next_due_date)],
        ["Days left", m.days_remaining >= 0 ? `${m.days_remaining}` : "0"],
      ].map(([l, v]) => (
        <div key={l}>
          <p className="text-[10px] uppercase tracking-wider text-zinc-500">{l}</p>
          <p className="mt-0.5 font-semibold">{v}</p>
        </div>
      ))}
    </div>
    <div className="mt-5 space-y-2 border-t border-zinc-800 pt-4 text-sm">
      {m.days_remaining >= 0 ? (
        <p className="flex items-center gap-2 text-zinc-300">
          <CalendarClock size={14} className="text-[#ccff00]" />
          Your membership expires in {m.days_remaining} days.
        </p>
      ) : (
        <p className="flex items-center gap-2 text-red-400"><AlertTriangle size={14} /> Your membership has expired.</p>
      )}
      {m.payment_status !== "paid" && (
        <p className="flex items-center gap-2 text-orange-400" data-testid="fee-due-warning">
          <AlertTriangle size={14} /> Your gym fee is due{m.overdue_days > 0 ? ` (${m.overdue_days} days overdue)` : ""}.
        </p>
      )}
      {m.gym?.phone && (
        <a href={`tel:${m.gym.phone}`} className="inline-flex items-center gap-2 text-zinc-400 hover:text-[#ccff00]">
          <Phone size={14} /> Call gym: {m.gym.phone}
        </a>
      )}
    </div>
  </div>
);

export default function MyGym() {
  const [memberships, setMemberships] = useState(null);
  const [requests, setRequests] = useState([]);

  useEffect(() => {
    api.get("/me/memberships").then(({ data }) => setMemberships(data));
    api.get("/me/requests").then(({ data }) => setRequests(data));
  }, []);

  return (
    <div className="space-y-6" data-testid="my-gym-page">
      <div>
        <p className="overline">Dashboard</p>
        <h1 className="font-display text-4xl sm:text-5xl">My gym</h1>
      </div>

      {memberships === null ? (
        <Skeleton className="h-56" />
      ) : memberships.length === 0 ? (
        <Empty icon={Dumbbell} title="No active membership" testId="no-membership-empty"
          subtitle="Discover a gym and send a membership request to get started."
          action={<Link to="/home"><Button className="bg-[#ccff00] text-black" data-testid="find-gym-btn">Find a gym</Button></Link>} />
      ) : (
        <div className="space-y-4">{memberships.map((m) => <Card key={m.membership_id} m={m} />)}</div>
      )}

      {requests.length > 0 && (
        <div className="card-surface p-5" data-testid="requests-section">
          <p className="overline">My membership requests</p>
          <div className="mt-3 space-y-3">
            {requests.map((r) => (
              <div key={r.request_id} className="flex items-center justify-between rounded-md border border-zinc-800 bg-zinc-950 p-3" data-testid="request-row">
                <div>
                  <p className="font-semibold">{r.gym_name}</p>
                  <p className="text-xs text-zinc-500">{r.plan_name} · {inr(r.plan_price)} · from {fmtDate(r.start_date)}</p>
                </div>
                <StatusBadge status={r.status} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
