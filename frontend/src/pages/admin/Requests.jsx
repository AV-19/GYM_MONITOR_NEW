import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Phone, Mail, Check, X, Inbox } from "lucide-react";
import { api, apiError, inr, fmtDate } from "@/lib/api";
import { Skeleton, Empty, StatusBadge } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import { Button } from "@/components/ui/button";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog";

export default function Requests() {
  const { gymId } = useGym();
  const [rows, setRows] = useState(null);
  const [filter, setFilter] = useState("pending");

  const load = () => {
    if (!gymId) return setRows([]);
    setRows(null);
    api.get(`/admin/gyms/${gymId}/requests`, { params: { status: filter } }).then(({ data }) => setRows(data));
  };
  useEffect(load, [gymId, filter]); // eslint-disable-line

  const act = async (id, action) => {
    try {
      await api.post(`/admin/requests/${id}/${action}`);
      toast.success(action === "accept" ? "Membership activated" : "Request rejected");
      load();
    } catch (e) { toast.error(apiError(e)); }
  };

  return (
    <div className="space-y-5" data-testid="admin-requests-page">
      <div>
        <p className="overline">Inbox</p>
        <h1 className="font-display text-4xl">Membership requests</h1>
      </div>

      <div className="flex flex-wrap gap-2">
        {["pending", "accepted", "rejected", ""].map((f) => (
          <button key={f || "all"} onClick={() => setFilter(f)} data-testid={`request-filter-${f || "all"}`}
            className={`rounded-md border px-3 py-1.5 text-xs font-semibold uppercase ${
              filter === f ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{f || "all"}</button>
        ))}
      </div>

      {rows === null ? <Skeleton className="h-40" /> : rows.length === 0 ? (
        <Empty icon={Inbox} title="No requests" subtitle="New membership requests will appear here." testId="requests-empty" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="requests-list">
          {rows.map((r) => (
            <div key={r.request_id} className="card-surface p-5" data-testid="request-card">
              <div className="flex items-start justify-between">
                <div>
                  <p className="font-display text-2xl leading-none">{r.name}</p>
                  <p className="mt-1 text-xs text-zinc-500">Requested {fmtDate(r.created_at)}</p>
                </div>
                <StatusBadge status={r.status} />
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
                {[["Plan", `${r.plan_name} · ${inr(r.plan_price)}`], ["Start date", fmtDate(r.start_date)],
                  ["Phone", r.phone], ["Email", r.email], ["Gender", r.gender || "-"],
                  ["Emergency", r.emergency_contact || "-"], ["Address", r.address || "-"],
                  ["Note", r.message || "-"]].map(([l, v]) => (
                  <div key={l}>
                    <p className="text-[10px] uppercase tracking-wider text-zinc-500">{l}</p>
                    <p className="truncate font-semibold">{v}</p>
                  </div>
                ))}
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <a href={`tel:${r.phone}`}><Button size="sm" variant="outline" className="border-zinc-700" data-testid="call-member-btn"><Phone size={14} className="mr-1" /> Call</Button></a>
                <a href={`mailto:${r.email}`}><Button size="sm" variant="outline" className="border-zinc-700" data-testid="email-member-btn"><Mail size={14} className="mr-1" /> Message</Button></a>
                {r.status === "pending" && (
                  <>
                    <AlertDialog>
                      <AlertDialogTrigger asChild>
                        <Button size="sm" className="bg-[#ccff00] text-black" data-testid="accept-request-btn"><Check size={14} className="mr-1" /> Accept</Button>
                      </AlertDialogTrigger>
                      <AlertDialogContent className="border-zinc-800 bg-zinc-900">
                        <AlertDialogHeader>
                          <AlertDialogTitle>Accept {r.name}?</AlertDialogTitle>
                          <AlertDialogDescription>
                            Membership will become ACTIVE on the {r.plan_name} plan from {fmtDate(r.start_date)}.
                            Expiry is calculated automatically.
                          </AlertDialogDescription>
                        </AlertDialogHeader>
                        <AlertDialogFooter>
                          <AlertDialogCancel className="border-zinc-700">Cancel</AlertDialogCancel>
                          <AlertDialogAction className="bg-[#ccff00] text-black" onClick={() => act(r.request_id, "accept")}
                            data-testid="confirm-accept-btn">Accept & activate</AlertDialogAction>
                        </AlertDialogFooter>
                      </AlertDialogContent>
                    </AlertDialog>
                    <Button size="sm" variant="outline" className="border-zinc-700 text-red-400"
                      onClick={() => act(r.request_id, "reject")} data-testid="reject-request-btn">
                      <X size={14} className="mr-1" /> Reject
                    </Button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
