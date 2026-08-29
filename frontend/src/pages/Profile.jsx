import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { LogOut } from "lucide-react";
import { api, apiError, fileUrl, fmtDate, inr, uploadImage } from "@/lib/api";
import { StatusBadge, Skeleton } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const [form, setForm] = useState(null);
  const [memberships, setMemberships] = useState(null);
  const [payments, setPayments] = useState([]);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (user) setForm({ name: user.name, email: user.email, phone: user.phone || "", profile_photo: user.profile_photo, dob: user.dob || "", gender: user.gender || "" });
    api.get("/me/memberships").then(({ data }) => setMemberships(data));
    api.get("/me/payments").then(({ data }) => setPayments(data));
  }, [user]);

  const onPhoto = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try { setForm({ ...form, profile_photo: await uploadImage(file) }); toast.success("Photo uploaded"); }
    catch (err) { toast.error(apiError(err)); }
  };

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const { data } = await api.put("/auth/me", form);
      setUser(data);
      toast.success("Profile updated");
    } catch (e2) { toast.error(apiError(e2)); } finally { setBusy(false); }
  };

  if (!form) return <Skeleton className="h-64" />;

  return (
    <div className="space-y-6" data-testid="profile-page">
      <div>
        <p className="overline">Account</p>
        <h1 className="font-display text-4xl sm:text-5xl">My profile</h1>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <form onSubmit={save} className="card-surface space-y-3 p-5">
          <div className="flex items-center gap-4">
            <div className="grid h-16 w-16 place-items-center overflow-hidden rounded-md bg-zinc-800 font-display text-2xl">
              {form.profile_photo ? <img src={fileUrl(form.profile_photo)} alt="" className="h-full w-full object-cover" /> : form.name[0]}
            </div>
            <div className="flex-1">
              <Label>Profile picture</Label>
              <Input type="file" accept="image/*" onChange={onPhoto} data-testid="profile-photo-input" className="mt-1 bg-zinc-950" />
            </div>
          </div>
          <div><Label>Full name</Label><Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} data-testid="profile-name-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Email</Label><Input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} data-testid="profile-email-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Phone</Label><Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} data-testid="profile-phone-input" className="mt-1 bg-zinc-950" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><Label>Date of birth</Label><Input type="date" value={form.dob} onChange={(e) => setForm({ ...form, dob: e.target.value })} data-testid="profile-dob-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Gender</Label>
              <select value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })} data-testid="profile-gender-select"
                className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
                <option value="">Select</option><option value="male">Male</option><option value="female">Female</option><option value="other">Other</option>
              </select></div>
          </div>
          <Button type="submit" disabled={busy} className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="profile-save-btn">
            {busy ? "Saving..." : "Save changes"}
          </Button>
          <Button type="button" variant="outline" onClick={async () => { await logout(); navigate("/login"); }}
            className="w-full border-zinc-700 text-red-400" data-testid="logout-btn">
            <LogOut size={14} className="mr-1" /> Logout
          </Button>
        </form>

        <div className="space-y-4">
          <div className="card-surface p-5">
            <p className="overline">Memberships</p>
            {memberships === null ? <Skeleton className="mt-3 h-20" /> : memberships.length === 0 ? (
              <p className="mt-3 text-sm text-zinc-500">Not a member of any gym yet.</p>
            ) : memberships.map((m) => (
              <div key={m.membership_id} className="mt-3 rounded-md border border-zinc-800 bg-zinc-950 p-3" data-testid="profile-membership">
                <div className="flex items-center justify-between">
                  <p className="font-semibold">{m.gym?.name}</p>
                  <StatusBadge status={m.display_status} />
                </div>
                <p className="mt-1 text-xs text-zinc-500">
                  {m.member_code} · {m.plan_name} · joined {fmtDate(m.start_date)} · expires {fmtDate(m.expiry_date)}
                </p>
              </div>
            ))}
          </div>
          <div className="card-surface p-5">
            <p className="overline">Payment history</p>
            {payments.length === 0 ? <p className="mt-3 text-sm text-zinc-500">No payments recorded yet.</p> : (
              <div className="mt-3 space-y-2">
                {payments.slice(0, 5).map((p) => (
                  <div key={p.payment_id} className="flex justify-between rounded-md border border-zinc-800 bg-zinc-950 p-2.5 text-sm">
                    <span className="text-zinc-400">{fmtDate(p.payment_date)} · {p.payment_method}</span>
                    <span className="font-semibold text-[#ccff00]">{inr(p.amount)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
