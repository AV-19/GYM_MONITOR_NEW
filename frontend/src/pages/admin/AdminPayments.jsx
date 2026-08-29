import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Wallet, Plus } from "lucide-react";
import { api, apiError, inr, fmtDate } from "@/lib/api";
import { Skeleton, Empty, StatusBadge, StatCard } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

const METHODS = ["Cash", "UPI", "Bank Transfer", "Card", "Online Payment"];

export default function AdminPayments() {
  const { gymId } = useGym();
  const [rows, setRows] = useState(null);
  const [members, setMembers] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ membership_id: "", amount: "", payment_method: "Cash", payment_date: new Date().toISOString().slice(0, 10), notes: "" });

  const load = () => {
    if (!gymId) return setRows([]);
    setRows(null);
    api.get(`/admin/gyms/${gymId}/payments`).then(({ data }) => setRows(data));
    api.get(`/admin/gyms/${gymId}/members`).then(({ data }) => setMembers(data));
  };
  useEffect(load, [gymId]); // eslint-disable-line

  const submit = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/payments", { ...form, gym_id: gymId, amount: Number(form.amount) });
      toast.success("Payment recorded and member notified");
      setOpen(false);
      load();
    } catch (e2) { toast.error(apiError(e2)); }
  };

  const total = (rows || []).reduce((s, p) => s + p.amount, 0);
  const month = (rows || []).filter((p) => String(p.payment_date).startsWith(new Date().toISOString().slice(0, 7)))
    .reduce((s, p) => s + p.amount, 0);

  return (
    <div className="space-y-5" data-testid="admin-payments-page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="overline">Collections</p>
          <h1 className="font-display text-4xl">Payments</h1>
        </div>
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="new-payment-btn">
              <Plus size={16} className="mr-1" /> Record payment
            </Button>
          </DialogTrigger>
          <DialogContent className="border-zinc-800 bg-zinc-900">
            <DialogHeader><DialogTitle className="font-display text-2xl">Record a payment</DialogTitle></DialogHeader>
            <form onSubmit={submit} className="space-y-3">
              <div><Label>Member</Label>
                <select required value={form.membership_id} onChange={(e) => {
                  const m = members.find((x) => x.membership_id === e.target.value);
                  setForm({ ...form, membership_id: e.target.value, amount: m?.fee || "" });
                }} data-testid="payment-member-select" className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
                  <option value="">Select member</option>
                  {members.map((m) => <option key={m.membership_id} value={m.membership_id}>{m.member_name} · {m.member_code}</option>)}
                </select></div>
              <div><Label>Amount (₹)</Label><Input type="number" required value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} data-testid="admin-payment-amount-input" className="mt-1 bg-zinc-950" /></div>
              <div><Label>Method</Label>
                <select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}
                  data-testid="admin-payment-method-select" className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
                  {METHODS.map((m) => <option key={m} value={m}>{m}</option>)}
                </select></div>
              <div><Label>Payment date</Label><Input type="date" value={form.payment_date} onChange={(e) => setForm({ ...form, payment_date: e.target.value })} data-testid="admin-payment-date-input" className="mt-1 bg-zinc-950" /></div>
              <div><Label>Notes</Label><Input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} data-testid="admin-payment-notes-input" className="mt-1 bg-zinc-950" /></div>
              <Button type="submit" className="w-full bg-[#ccff00] text-black" data-testid="admin-payment-submit-btn">Save payment</Button>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Total collected" value={inr(total)} tone="primary" icon={Wallet} testId="payments-total" />
        <StatCard label="This month" value={inr(month)} testId="payments-month" />
        <StatCard label="Transactions" value={(rows || []).length} testId="payments-count" />
      </div>

      {rows === null ? <Skeleton className="h-56" /> : rows.length === 0 ? (
        <Empty icon={Wallet} title="No payments recorded" subtitle="Record your first membership fee payment." testId="admin-payments-empty" />
      ) : (
        <div className="card-surface overflow-x-auto" data-testid="admin-payments-table">
          <table className="w-full text-sm">
            <thead className="border-b border-zinc-800 text-left text-xs uppercase tracking-wider text-zinc-500">
              <tr>{["Receipt", "Member", "Plan", "Amount", "Method", "Date", "Period", "Status"].map((h) => (
                <th key={h} className="whitespace-nowrap px-3 py-3">{h}</th>))}</tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.payment_id} className="border-b border-zinc-800/60" data-testid="admin-payment-row">
                  <td className="whitespace-nowrap px-3 py-3 font-mono text-xs">{p.receipt_number}</td>
                  <td className="whitespace-nowrap px-3 py-3 font-semibold">{p.member_name}</td>
                  <td className="whitespace-nowrap px-3 py-3">{p.plan_name}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-[#ccff00]">{inr(p.amount)}</td>
                  <td className="whitespace-nowrap px-3 py-3">{p.payment_method}</td>
                  <td className="whitespace-nowrap px-3 py-3">{fmtDate(p.payment_date)}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-xs text-zinc-400">{fmtDate(p.period_start)} → {fmtDate(p.period_end)}</td>
                  <td className="px-3 py-3"><StatusBadge status={p.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
