import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { CheckCircle2 } from "lucide-react";
import { api, apiError, inr } from "@/lib/api";
import { Skeleton } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/context/AuthContext";

export default function JoinGym() {
  const { gymId } = useParams();
  const { user } = useAuth();
  const [gym, setGym] = useState(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: "", phone: "", email: "", gender: "", dob: "", address: "",
    emergency_contact: "", plan_id: "", start_date: new Date().toISOString().slice(0, 10), message: "",
  });

  useEffect(() => {
    api.get(`/gyms/${gymId}`).then(({ data }) => {
      setGym(data);
      setForm((f) => ({
        ...f, name: user?.name || "", phone: user?.phone || "", email: user?.email || "",
        gender: user?.gender || "", dob: user?.dob || "", plan_id: data.plans?.[0]?.plan_id || "",
      }));
    });
  }, [gymId, user]);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/gyms/${gymId}/join`, form);
      setDone(true);
    } catch (e2) { toast.error(apiError(e2)); } finally { setBusy(false); }
  };

  if (!gym) return <Skeleton className="h-96" />;

  if (done)
    return (
      <div className="card-surface mx-auto max-w-lg p-8 text-center" data-testid="join-success">
        <CheckCircle2 size={48} className="mx-auto text-[#ccff00]" />
        <h1 className="mt-4 font-display text-3xl">Request sent</h1>
        <p className="mt-3 text-sm text-zinc-300">
          Your gym registration request has been sent to the gym owner. The gym owner will contact you for
          confirmation and payment.
        </p>
        <Button className="mt-6 bg-[#ccff00] text-black" onClick={() => navigate("/my-gym")} data-testid="go-to-my-gym-btn">
          Go to My Gym
        </Button>
      </div>
    );

  return (
    <div className="mx-auto max-w-2xl" data-testid="join-gym-page">
      <p className="overline">Join gym</p>
      <h1 className="font-display text-4xl">{gym.name}</h1>
      <form onSubmit={submit} className="card-surface mt-5 space-y-4 p-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <div><Label>Name</Label><Input required value={form.name} onChange={set("name")} data-testid="join-name-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Phone number</Label><Input required value={form.phone} onChange={set("phone")} data-testid="join-phone-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Email</Label><Input type="email" required value={form.email} onChange={set("email")} data-testid="join-email-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Gender</Label>
            <select value={form.gender} onChange={set("gender")} data-testid="join-gender-select"
              className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
              <option value="">Select</option><option value="male">Male</option><option value="female">Female</option><option value="other">Other</option>
            </select></div>
          <div><Label>Date of birth</Label><Input type="date" value={form.dob || ""} onChange={set("dob")} data-testid="join-dob-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Emergency contact</Label><Input value={form.emergency_contact} onChange={set("emergency_contact")} data-testid="join-emergency-input" className="mt-1 bg-zinc-950" /></div>
        </div>
        <div><Label>Address</Label><Input value={form.address} onChange={set("address")} data-testid="join-address-input" className="mt-1 bg-zinc-950" /></div>
        <div>
          <Label>Membership plan</Label>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {(gym.plans || []).map((p) => (
              <button type="button" key={p.plan_id} onClick={() => setForm({ ...form, plan_id: p.plan_id })}
                data-testid={`join-plan-${p.name.toLowerCase().replace(/\s/g, "-")}`}
                className={`rounded-md border p-3 text-left ${form.plan_id === p.plan_id ? "border-[#ccff00] bg-[#ccff00]/10" : "border-zinc-800"}`}>
                <p className="font-display text-xl">{p.name}</p>
                <p className="text-sm text-[#ccff00]">{inr(p.price)} · {p.duration_months}m</p>
              </button>
            ))}
          </div>
        </div>
        <div><Label>Preferred start date</Label><Input type="date" required value={form.start_date} onChange={set("start_date")} data-testid="join-start-date-input" className="mt-1 bg-zinc-950" /></div>
        <div><Label>Note / message (optional)</Label><Textarea value={form.message} onChange={set("message")} data-testid="join-message-input" className="mt-1 bg-zinc-950" /></div>
        <Button type="submit" disabled={busy} data-testid="join-submit-btn" className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]">
          {busy ? "Sending..." : "Send membership request"}
        </Button>
      </form>
    </div>
  );
}
