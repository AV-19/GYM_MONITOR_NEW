import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Search, Phone, Mail, Users, Wallet, CalendarPlus, Ban, Trash2 } from "lucide-react";
import { api, apiError, inr, fmtDate } from "@/lib/api";
import { Skeleton, Empty, StatusBadge } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const FILTERS = [["", "All"], ["active", "Active"], ["expired", "Expired"], ["due", "Payment Due"],
  ["expiring", "Expiring Soon"], ["new", "New Members"]];
const METHODS = ["Cash", "UPI", "Bank Transfer", "Card", "Online Payment"];

export default function Members() {
  const { gymId } = useGym();
  const [rows, setRows] = useState(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [pay, setPay] = useState(null);
  const [view, setView] = useState(null);
  const [form, setForm] = useState({ amount: "", payment_method: "Cash", payment_date: new Date().toISOString().slice(0, 10), notes: "" });

  const load = () => {
    if (!gymId) return setRows([]);
    setRows(null);
    api.get(`/admin/gyms/${gymId}/members`, { params: { search, filter } }).then(({ data }) => setRows(data));
  };
  useEffect(() => {
    const t = setTimeout(load, search ? 350 : 0);
    return () => clearTimeout(t);
  }, [gymId, filter, search]); // eslint-disable-line

  const openPay = (m) => {
    setPay(m);
    setForm({ amount: m.fee, payment_method: "Cash", payment_date: new Date().toISOString().slice(0, 10), notes: "" });
  };

  const record = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/payments", {
        gym_id: gymId, membership_id: pay.membership_id, amount: Number(form.amount),
        payment_method: form.payment_method, payment_date: form.payment_date, notes: form.notes,
      });
      toast.success("Payment recorded");
      setPay(null);
      load();
    } catch (e2) { toast.error(apiError(e2)); }
  };

  const action = async (m, kind) => {
    try {
      if (kind === "extend") await api.post(`/admin/members/${m.membership_id}/extend`, { months: 1 });
      if (kind === "suspend") await api.post(`/admin/members/${m.membership_id}/suspend`);
      if (kind === "delete") {
        if (!window.confirm(`Remove ${m.member_name}?`)) return;
        await api.delete(`/admin/members/${m.membership_id}`);
      }
      toast.success("Updated");
      load();
    } catch (e) { toast.error(apiError(e)); }
  };

  return (
    <div className="space-y-5" data-testid="admin-members-page">
      <div>
        <p className="overline">Directory</p>
        <h1 className="font-display text-4xl">Members</h1>
      </div>

      <div className="flex flex-wrap gap-2">
        <form onSubmit={(e) => { e.preventDefault(); load(); }} className="relative flex-1 min-w-[220px]">
          <Search size={16} className="absolute left-3 top-3 text-zinc-500" />
          <Input placeholder="Search name, phone, email or membership ID" value={search}
            onChange={(e) => setSearch(e.target.value)} data-testid="member-search-input" className="bg-zinc-900 pl-9" />
        </form>
        {FILTERS.map(([v, l]) => (
          <button key={v || "all"} onClick={() => setFilter(v)} data-testid={`member-filter-${v || "all"}`}
            className={`rounded-md border px-3 py-1.5 text-xs font-semibold uppercase ${
              filter === v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{l}</button>
        ))}
      </div>

      {rows === null ? <Skeleton className="h-64" /> : rows.length === 0 ? (
        <Empty icon={Users} title="No members found" subtitle="Accept a membership request to add your first member." testId="members-empty" />
      ) : (
        <div className="card-surface overflow-x-auto" data-testid="members-table">
          <table className="w-full text-sm">
            <thead className="border-b border-zinc-800 text-left text-xs uppercase tracking-wider text-zinc-500">
              <tr>{["Member", "Phone", "Email", "Plan", "Join", "Expiry", "Fee", "Payment", "Status", "Actions"].map((h) => (
                <th key={h} className="whitespace-nowrap px-3 py-3">{h}</th>))}</tr>
            </thead>
            <tbody>
              {rows.map((m) => (
                <tr key={m.membership_id} className="border-b border-zinc-800/60 hover:bg-zinc-900/60" data-testid="member-row">
                  <td className="whitespace-nowrap px-3 py-3">
                    <button onClick={() => setView(m)} className="font-semibold hover:text-[#ccff00]" data-testid="view-member-btn">{m.member_name}</button>
                    <p className="font-mono text-[10px] text-zinc-500">{m.member_code}</p>
                  </td>
                  <td className="whitespace-nowrap px-3 py-3">{m.phone}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-zinc-400">{m.email}</td>
                  <td className="whitespace-nowrap px-3 py-3">{m.plan_name}</td>
                  <td className="whitespace-nowrap px-3 py-3">{fmtDate(m.start_date)}</td>
                  <td className="whitespace-nowrap px-3 py-3">{fmtDate(m.expiry_date)}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-[#ccff00]">{inr(m.fee)}</td>
                  <td className="px-3 py-3"><StatusBadge status={m.payment_status} /></td>
                  <td className="px-3 py-3"><StatusBadge status={m.display_status} /></td>
                  <td className="whitespace-nowrap px-3 py-3">
                    <div className="flex gap-1">
                      <a href={`tel:${m.phone}`}><Button size="icon" variant="ghost" data-testid="member-call-btn"><Phone size={14} /></Button></a>
                      <a href={`mailto:${m.email}`}><Button size="icon" variant="ghost" data-testid="member-mail-btn"><Mail size={14} /></Button></a>
                      <Button size="icon" variant="ghost" onClick={() => openPay(m)} data-testid="record-payment-btn"><Wallet size={14} className="text-[#ccff00]" /></Button>
                      <Button size="icon" variant="ghost" onClick={() => action(m, "extend")} data-testid="extend-membership-btn"><CalendarPlus size={14} /></Button>
                      <Button size="icon" variant="ghost" onClick={() => action(m, "suspend")} data-testid="suspend-membership-btn"><Ban size={14} className="text-amber-400" /></Button>
                      <Button size="icon" variant="ghost" onClick={() => action(m, "delete")} data-testid="delete-membership-btn"><Trash2 size={14} className="text-red-400" /></Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Dialog open={!!pay} onOpenChange={() => setPay(null)}>
        <DialogContent className="border-zinc-800 bg-zinc-900" data-testid="record-payment-dialog">
          <DialogHeader><DialogTitle className="font-display text-2xl">Record payment · {pay?.member_name}</DialogTitle></DialogHeader>
          <form onSubmit={record} className="space-y-3">
            <div><Label>Amount (₹)</Label><Input type="number" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} data-testid="payment-amount-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Payment method</Label>
              <select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}
                data-testid="payment-method-select" className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
                {METHODS.map((m) => <option key={m} value={m}>{m}</option>)}
              </select></div>
            <div><Label>Payment date</Label><Input type="date" value={form.payment_date} onChange={(e) => setForm({ ...form, payment_date: e.target.value })} data-testid="payment-date-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Notes</Label><Input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} data-testid="payment-notes-input" className="mt-1 bg-zinc-950" /></div>
            <Button type="submit" className="w-full bg-[#ccff00] text-black" data-testid="payment-submit-btn">Save payment</Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={!!view} onOpenChange={() => setView(null)}>
        <DialogContent className="border-zinc-800 bg-zinc-900" data-testid="member-profile-dialog">
          <DialogHeader><DialogTitle className="font-display text-2xl">{view?.member_name}</DialogTitle></DialogHeader>
          {view && (
            <div className="space-y-1.5 text-sm">
              {[["Membership ID", view.member_code], ["Phone", view.phone], ["Email", view.email],
                ["Plan", view.plan_name], ["Fee", inr(view.fee)], ["Start", fmtDate(view.start_date)],
                ["Expiry", fmtDate(view.expiry_date)], ["Days remaining", view.days_remaining],
                ["Payment", view.payment_status.toUpperCase()], ["Status", view.display_status],
                ["Address", view.address || "-"], ["Emergency contact", view.emergency_contact || "-"]].map(([l, v]) => (
                <div key={l} className="flex justify-between border-b border-zinc-800 py-1.5">
                  <span className="text-zinc-500">{l}</span><span className="font-semibold">{v}</span>
                </div>
              ))}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
