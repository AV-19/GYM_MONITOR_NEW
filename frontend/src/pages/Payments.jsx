import { useEffect, useState } from "react";
import { Receipt, Download } from "lucide-react";
import { api, inr, fmtDate } from "@/lib/api";
import { Skeleton, Empty, StatusBadge } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

export default function Payments() {
  const [payments, setPayments] = useState(null);
  const [dues, setDues] = useState([]);
  const [receipt, setReceipt] = useState(null);

  useEffect(() => {
    api.get("/me/payments").then(({ data }) => setPayments(data));
    api.get("/me/memberships").then(({ data }) => setDues(data.filter((m) => m.payment_status !== "paid")));
  }, []);

  const download = (p) => {
    const text = `GYM MONITOR RECEIPT\n\nReceipt: ${p.receipt_number}\nGym: ${p.gym_name}\nMember: ${p.member_name}\nPlan: ${p.plan_name}\nAmount: ${inr(p.amount)}\nMethod: ${p.payment_method}\nDate: ${p.payment_date}\nPeriod: ${p.period_start} to ${p.period_end}\nStatus: ${p.status.toUpperCase()}\n`;
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = document.createElement("a");
    a.href = url; a.download = `${p.receipt_number}.txt`; a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6" data-testid="payments-page">
      <div>
        <p className="overline">Fees</p>
        <h1 className="font-display text-4xl sm:text-5xl">Payments</h1>
      </div>

      {dues.map((m) => (
        <div key={m.membership_id} className="rounded-md border border-orange-500/30 bg-orange-500/10 p-4" data-testid="due-banner">
          <p className="font-semibold text-orange-300">
            {inr(m.fee)} due for {m.gym?.name} — {m.payment_status.toUpperCase()}
          </p>
          <p className="mt-1 text-xs text-orange-200/80">Next due date {fmtDate(m.next_due_date)}. Pay at the gym counter; the owner will record it here.</p>
        </div>
      ))}

      {payments === null ? (
        <Skeleton className="h-48" />
      ) : payments.length === 0 ? (
        <Empty icon={Receipt} title="No payments yet" subtitle="Your payment history will appear here once the gym records a payment." testId="payments-empty" />
      ) : (
        <div className="card-surface overflow-x-auto" data-testid="payments-table">
          <table className="w-full text-sm">
            <thead className="border-b border-zinc-800 text-left text-xs uppercase tracking-wider text-zinc-500">
              <tr>{["Receipt", "Gym", "Amount", "Method", "Date", "Period", "Status", ""].map((h) => <th key={h} className="whitespace-nowrap px-4 py-3">{h}</th>)}</tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.payment_id} className="border-b border-zinc-800/60" data-testid="payment-row">
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{p.receipt_number}</td>
                  <td className="whitespace-nowrap px-4 py-3">{p.gym_name}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-semibold text-[#ccff00]">{inr(p.amount)}</td>
                  <td className="whitespace-nowrap px-4 py-3">{p.payment_method}</td>
                  <td className="whitespace-nowrap px-4 py-3">{fmtDate(p.payment_date)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-zinc-400">{fmtDate(p.period_start)} → {fmtDate(p.period_end)}</td>
                  <td className="px-4 py-3"><StatusBadge status={p.status} /></td>
                  <td className="px-4 py-3">
                    <Button size="sm" variant="ghost" onClick={() => setReceipt(p)} data-testid="view-receipt-btn">View</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Dialog open={!!receipt} onOpenChange={() => setReceipt(null)}>
        <DialogContent className="border-zinc-800 bg-zinc-900" data-testid="receipt-dialog">
          <DialogHeader><DialogTitle className="font-display text-2xl">Receipt {receipt?.receipt_number}</DialogTitle></DialogHeader>
          {receipt && (
            <div className="space-y-2 text-sm">
              {[["Gym", receipt.gym_name], ["Member", receipt.member_name], ["Plan", receipt.plan_name],
                ["Amount", inr(receipt.amount)], ["Method", receipt.payment_method],
                ["Paid on", fmtDate(receipt.payment_date)],
                ["Period", `${fmtDate(receipt.period_start)} → ${fmtDate(receipt.period_end)}`],
                ["Status", receipt.status.toUpperCase()]].map(([l, v]) => (
                <div key={l} className="flex justify-between border-b border-zinc-800 py-1.5">
                  <span className="text-zinc-500">{l}</span><span className="font-semibold">{v}</span>
                </div>
              ))}
              <Button onClick={() => download(receipt)} className="mt-3 w-full bg-[#ccff00] text-black" data-testid="download-receipt-btn">
                <Download size={14} className="mr-1" /> Download receipt
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
