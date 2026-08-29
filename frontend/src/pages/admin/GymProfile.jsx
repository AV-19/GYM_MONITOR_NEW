import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Plus, Trash2, Save, AlertTriangle, EyeOff, Eye, Download } from "lucide-react";
import { api, apiError, fileUrl, uploadImage } from "@/lib/api";
import { Skeleton } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog";

const EMPTY = {
  name: "", description: "", address: "", city: "", phone: "", email: "",
  opening_hours: "6:00 AM - 10:00 PM", logo: null, cover_image: null, latitude: null, longitude: null,
  facilities: [], equipment: [], rules: [], photos: [], weekly_schedule: [], plans: [], reminder_days: 7,
};

const ListField = ({ label, value, onChange, testId }) => {
  const [text, setText] = useState("");
  return (
    <div>
      <Label>{label}</Label>
      <div className="mt-1 flex gap-2">
        <Input value={text} onChange={(e) => setText(e.target.value)} data-testid={`${testId}-input`}
          placeholder={`Add ${label.toLowerCase()}`} className="bg-zinc-950" />
        <Button type="button" variant="outline" className="border-zinc-700" data-testid={`${testId}-add-btn`}
          onClick={() => { if (text.trim()) { onChange([...value, text.trim()]); setText(""); } }}>
          <Plus size={14} />
        </Button>
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        {value.map((v, i) => (
          <span key={`${v}-${i}`} className="flex items-center gap-1 rounded bg-zinc-800 px-2 py-1 text-xs">
            {v}
            <button type="button" onClick={() => onChange(value.filter((_, j) => j !== i))} className="text-red-400">×</button>
          </span>
        ))}
      </div>
    </div>
  );
};

export default function GymProfile() {
  const { gym, gymId, reloadGyms, selectGym, gyms } = useGym();
  const [form, setForm] = useState(null);
  const [busy, setBusy] = useState(false);
  const [confirmName, setConfirmName] = useState("");
  const [deleting, setDeleting] = useState(false);
  const navigate = useNavigate();
  const [waEnabled, setWaEnabled] = useState(null);
  const [smsEnabled, setSmsEnabled] = useState(false);
  const [smsPhone, setSmsPhone] = useState("");
  const [smsBusy, setSmsBusy] = useState(false);
  const [smsResult, setSmsResult] = useState("");
  const [waPhone, setWaPhone] = useState("");
  const [waBusy, setWaBusy] = useState(false);
  const [waResult, setWaResult] = useState("");
  const [waDiag, setWaDiag] = useState(null);

  const loadDiag = () =>
    api.get("/admin/whatsapp/diagnostics").then(({ data }) => setWaDiag(data)).catch(() => {});

  const testWhatsapp = async () => {
    setWaBusy(true);
    setWaResult("");
    try {
      const { data } = await api.post("/admin/whatsapp/test", { phone: waPhone });
      setWaResult(`Sent (status: ${data.status}). Check WhatsApp on ${waPhone}.`);
      toast.success("Test WhatsApp message sent");
    } catch (e) {
      setWaResult(apiError(e));
      toast.error("WhatsApp test failed");
    } finally { setWaBusy(false); loadDiag(); }
  };

  const testSms = async () => {
    setSmsBusy(true);
    setSmsResult("");
    try {
      const { data } = await api.post("/admin/sms/test", { phone: smsPhone });
      setSmsResult(`Sent (status: ${data.status}). Check messages on ${smsPhone}.`);
      toast.success("Test SMS sent");
    } catch (e) {
      setSmsResult(apiError(e));
      toast.error("SMS test failed");
    } finally { setSmsBusy(false); loadDiag(); }
  };

  useEffect(() => {
    api.get("/integrations/status").then(({ data }) => {
      setWaEnabled(data.whatsapp);
      setSmsEnabled(data.sms);
    }).catch(() => setWaEnabled(false));
    loadDiag();
  }, []);

  useEffect(() => {
    if (gym) {
      const { member_count, starting_price, owner_id, created_at, gym_id, rating, review_count, ...rest } = gym;
      setForm({ ...EMPTY, ...rest });
    } else if (gym === null && !gymId) {
      setForm({ ...EMPTY });
    }
  }, [gym, gymId]);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const onImage = (key) => async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const url = await uploadImage(file);
      setForm((f) => (key === "photos" ? { ...f, photos: [...f.photos, url] } : { ...f, [key]: url }));
      toast.success("Image uploaded");
    } catch (err) { toast.error(apiError(err)); }
  };

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = { ...form, reminder_days: Number(form.reminder_days) || 7,
        plans: form.plans.map((p) => ({ ...p, price: Number(p.price), duration_months: Number(p.duration_months) })) };
      if (gymId) {
        await api.put(`/admin/gyms/${gymId}`, payload);
        toast.success("Gym profile updated");
      } else {
        const { data } = await api.post("/admin/gyms", payload);
        selectGym(data.gym_id);
        toast.success("Gym created");
      }
      await reloadGyms();
    } catch (e2) { toast.error(apiError(e2)); } finally { setBusy(false); }
  };

  const toggleVisibility = async () => {
    const hidden = !(gym?.is_hidden);
    try {
      await api.put(`/admin/gyms/${gymId}/visibility`, { hidden });
      toast.success(hidden ? "Gym paused and hidden from search" : "Gym is live in search again");
      await reloadGyms();
    } catch (e) { toast.error(apiError(e)); }
  };

  const exportCsv = async (kind) => {
    try {
      const res = await api.get(`/admin/gyms/${gymId}/export`, { params: { kind }, responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(gym?.name || "gym").replace(/\s+/g, "_").toLowerCase()}_${kind}.csv`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success(`${kind === "payments" ? "Payments" : "Members"} list downloaded`);
    } catch (e) { toast.error(apiError(e)); }
  };

  const deleteGym = async () => {    setDeleting(true);
    try {
      const { data } = await api.delete(`/admin/gyms/${gymId}`, { params: { confirm_name: confirmName } });
      toast.success(`${data.gym_name} removed from GYM MONITOR`);
      const remaining = (gyms || []).filter((g) => g.gym_id !== gymId);
      selectGym(remaining[0]?.gym_id || "");
      setConfirmName("");
      await reloadGyms();
      navigate(remaining.length ? "/admin" : "/admin/gym");
    } catch (e) { toast.error(apiError(e)); } finally { setDeleting(false); }
  };

  if (!form) return <Skeleton className="h-96" />;

  const updatePlan = (i, k, v) =>
    setForm({ ...form, plans: form.plans.map((p, j) => (j === i ? { ...p, [k]: v } : p)) });

  return (
    <form onSubmit={save} className="space-y-5" data-testid="admin-gym-profile-page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="overline">Settings</p>
          <h1 className="font-display text-4xl">{gymId ? "Gym profile" : "Create your gym"}</h1>
        </div>
        <Button type="submit" disabled={busy} className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="save-gym-btn">
          <Save size={16} className="mr-1" /> {busy ? "Saving..." : "Save changes"}
        </Button>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card-surface space-y-3 p-5">
          <p className="overline">Basics</p>
          <div><Label>Gym name</Label><Input required value={form.name} onChange={set("name")} data-testid="gym-name-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Description</Label><Textarea value={form.description} onChange={set("description")} data-testid="gym-description-input" className="mt-1 bg-zinc-950" /></div>
          <div><Label>Address</Label><Input value={form.address} onChange={set("address")} data-testid="gym-address-input" className="mt-1 bg-zinc-950" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><Label>City</Label><Input value={form.city} onChange={set("city")} data-testid="gym-city-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Opening hours</Label><Input value={form.opening_hours} onChange={set("opening_hours")} data-testid="gym-hours-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Phone</Label><Input value={form.phone} onChange={set("phone")} data-testid="gym-phone-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Email</Label><Input value={form.email} onChange={set("email")} data-testid="gym-email-input" className="mt-1 bg-zinc-950" /></div>
            <div><Label>Latitude</Label><Input value={form.latitude ?? ""} onChange={(e) => setForm({ ...form, latitude: e.target.value === "" ? null : Number(e.target.value) })} className="mt-1 bg-zinc-950" /></div>
            <div><Label>Longitude</Label><Input value={form.longitude ?? ""} onChange={(e) => setForm({ ...form, longitude: e.target.value === "" ? null : Number(e.target.value) })} className="mt-1 bg-zinc-950" /></div>
          </div>
          <div><Label>Reminder period (days before expiry)</Label>
            <Input type="number" value={form.reminder_days} onChange={set("reminder_days")} data-testid="gym-reminder-days-input" className="mt-1 bg-zinc-950" /></div>
          <div className="rounded-md border border-zinc-800 bg-zinc-950 p-3 text-xs" data-testid="whatsapp-status">
            <p className="font-semibold text-zinc-300">WhatsApp notifications</p>
            <p className="mt-1 text-zinc-500">
              {waEnabled === null ? "Checking..." : waEnabled
                ? "Connected. Send a test below — the number must have joined your Twilio sandbox first."
                : "Not connected. Add your Twilio Account SID, Auth Token and WhatsApp sender number to switch this on. Members keep getting in-app and email notifications meanwhile."}
            </p>
            {waEnabled && (
              <div className="mt-2 flex gap-2">
                <Input value={waPhone} onChange={(e) => setWaPhone(e.target.value)} placeholder="+919876543210"
                  data-testid="whatsapp-test-phone-input" className="h-9 bg-zinc-900" />
                <Button type="button" size="sm" variant="outline" className="border-zinc-700" disabled={waBusy}
                  data-testid="whatsapp-test-btn" onClick={testWhatsapp}>
                  {waBusy ? "Sending..." : "Send test"}
                </Button>
              </div>
            )}
            {waResult && <p className="mt-2 text-zinc-400" data-testid="whatsapp-test-result">{waResult}</p>}
            {waEnabled && waDiag?.sandbox && (
              <p className="mt-2 text-amber-400/90" data-testid="whatsapp-sandbox-note">
                Sandbox mode: each phone must first WhatsApp your join code to {waDiag.sender.replace("whatsapp:", "")}
                {" "}(Twilio Console → Messaging → Try it out → Send a WhatsApp message). Until then Twilio
                blocks messages to that number.
              </p>
            )}
            {waDiag?.attempts?.length > 0 && (
              <div className="mt-3 border-t border-zinc-800 pt-2" data-testid="whatsapp-attempts">
                <p className="font-semibold text-zinc-300">Recent message attempts</p>
                <div className="mt-1 space-y-1">
                  {waDiag.attempts.slice(0, 5).map((a, i) => (
                    <p key={i} className={a.ok ? "text-green-400" : "text-red-400"} data-testid="whatsapp-attempt-row">
                      [{(a.channel || "whatsapp").toUpperCase()}] {a.ok ? "Delivered" : "Failed"} → {a.name} ({a.phone}) · {a.title}
                      {!a.ok && a.error ? ` — ${a.error}` : ""}
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="rounded-md border border-zinc-800 bg-zinc-950 p-3 text-xs" data-testid="sms-status">
            <p className="font-semibold text-zinc-300">Text message (SMS) notifications</p>
            <p className="mt-1 text-zinc-500">
              {smsEnabled
                ? "Connected. Members also get their notifications as a text message."
                : "Not connected. Buy an SMS-capable Twilio number (Console → Phone Numbers → Buy a number) and set it as the SMS sender to switch this on."}
            </p>
            {smsEnabled && (
              <div className="mt-2 flex gap-2">
                <Input value={smsPhone} onChange={(e) => setSmsPhone(e.target.value)} placeholder="+919876543210"
                  data-testid="sms-test-phone-input" className="h-9 bg-zinc-900" />
                <Button type="button" size="sm" variant="outline" className="border-zinc-700" disabled={smsBusy}
                  data-testid="sms-test-btn" onClick={testSms}>
                  {smsBusy ? "Sending..." : "Send test"}
                </Button>
              </div>
            )}
            {smsResult && <p className="mt-2 text-zinc-400" data-testid="sms-test-result">{smsResult}</p>}
          </div>
        </div>

        <div className="card-surface space-y-3 p-5">
          <p className="overline">Branding</p>
          <div className="flex items-center gap-3">
            {form.logo && <img src={fileUrl(form.logo)} alt="logo" className="h-16 w-16 rounded-md object-cover" />}
            <div className="flex-1"><Label>Gym logo</Label><Input type="file" accept="image/*" onChange={onImage("logo")} data-testid="gym-logo-input" className="mt-1 bg-zinc-950" /></div>
          </div>
          <div className="flex items-center gap-3">
            {form.cover_image && <img src={fileUrl(form.cover_image)} alt="cover" className="h-16 w-24 rounded-md object-cover" />}
            <div className="flex-1"><Label>Cover image</Label><Input type="file" accept="image/*" onChange={onImage("cover_image")} data-testid="gym-cover-input" className="mt-1 bg-zinc-950" /></div>
          </div>
          <div><Label>Gym photos</Label><Input type="file" accept="image/*" onChange={onImage("photos")} data-testid="gym-photos-input" className="mt-1 bg-zinc-950" />
            <div className="mt-2 flex flex-wrap gap-2">
              {form.photos.map((p, i) => (
                <div key={i} className="relative">
                  <img src={fileUrl(p)} alt="" className="h-16 w-24 rounded-md object-cover" />
                  <button type="button" onClick={() => setForm({ ...form, photos: form.photos.filter((_, j) => j !== i) })}
                    className="absolute -right-1 -top-1 rounded-full bg-red-500 px-1 text-xs">×</button>
                </div>
              ))}
            </div>
          </div>
          <ListField label="Facilities" value={form.facilities} onChange={(v) => setForm({ ...form, facilities: v })} testId="gym-facilities" />
          <ListField label="Equipment" value={form.equipment} onChange={(v) => setForm({ ...form, equipment: v })} testId="gym-equipment" />
          <ListField label="Rules" value={form.rules} onChange={(v) => setForm({ ...form, rules: v })} testId="gym-rules" />
          <ListField label="Weekly schedule" value={form.weekly_schedule} onChange={(v) => setForm({ ...form, weekly_schedule: v })} testId="gym-schedule" />
        </div>
      </div>

      <div className="card-surface p-5">
        <div className="flex items-center justify-between">
          <p className="overline">Membership plans & fees</p>
          <Button type="button" variant="outline" className="border-zinc-700" data-testid="add-plan-btn"
            onClick={() => setForm({ ...form, plans: [...form.plans, { name: "", duration_months: 1, price: 0, description: "" }] })}>
            <Plus size={14} className="mr-1" /> Add plan
          </Button>
        </div>
        <div className="mt-3 space-y-3">
          {form.plans.length === 0 && <p className="text-sm text-zinc-500">No plans yet. Add Monthly, Quarterly, Half Yearly and Yearly plans.</p>}
          {form.plans.map((p, i) => (
            <div key={i} className="grid gap-2 rounded-md border border-zinc-800 bg-zinc-950 p-3 sm:grid-cols-5" data-testid="plan-editor-row">
              <Input placeholder="Plan name" value={p.name} onChange={(e) => updatePlan(i, "name", e.target.value)} data-testid="plan-name-input" className="bg-zinc-900" />
              <Input type="number" placeholder="Months" value={p.duration_months} onChange={(e) => updatePlan(i, "duration_months", e.target.value)} data-testid="plan-duration-input" className="bg-zinc-900" />
              <Input type="number" placeholder="Price ₹" value={p.price} onChange={(e) => updatePlan(i, "price", e.target.value)} data-testid="plan-price-input" className="bg-zinc-900" />
              <Input placeholder="Description" value={p.description || ""} onChange={(e) => updatePlan(i, "description", e.target.value)} className="bg-zinc-900 sm:col-span-1" />
              <Button type="button" variant="ghost" className="text-red-400" data-testid="remove-plan-btn"
                onClick={() => setForm({ ...form, plans: form.plans.filter((_, j) => j !== i) })}>
                <Trash2 size={14} />
              </Button>
            </div>
          ))}
        </div>
      </div>

      {gymId && (
        <div className="card-surface p-5" data-testid="gym-visibility-card">
          <p className="overline">Visibility & data</p>
          <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="font-display text-2xl">
                {gym?.is_hidden ? "This gym is paused" : "This gym is live"}
              </p>
              <p className="mt-1 max-w-xl text-sm text-zinc-400">
                {gym?.is_hidden
                  ? "It is hidden from gym search and not accepting new membership requests. Existing members, payments and community posts are untouched."
                  : "Pause it to hide the gym from search and stop new membership requests, without deleting any member history. You can unpause any time."}
              </p>
            </div>
            <Button type="button" variant="outline" onClick={toggleVisibility}
              className={gym?.is_hidden ? "border-[#ccff00]/50 text-[#ccff00]" : "border-zinc-700"}
              data-testid="toggle-visibility-btn">
              {gym?.is_hidden ? <><Eye size={14} className="mr-1" /> Make gym live</>
                : <><EyeOff size={14} className="mr-1" /> Pause gym</>}
            </Button>
          </div>
          <div className="mt-4 flex flex-wrap gap-2 border-t border-zinc-800 pt-4">
            <Button type="button" variant="outline" className="border-zinc-700" onClick={() => exportCsv("members")}
              data-testid="export-members-btn">
              <Download size={14} className="mr-1" /> Export members (CSV)
            </Button>
            <Button type="button" variant="outline" className="border-zinc-700" onClick={() => exportCsv("payments")}
              data-testid="export-payments-btn">
              <Download size={14} className="mr-1" /> Export payments (CSV)
            </Button>
          </div>
        </div>
      )}

      {gymId && (
        <div className="rounded-md border border-red-500/40 bg-red-500/5 p-5" data-testid="danger-zone">
          <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-red-400">
            <AlertTriangle size={14} /> Danger zone
          </p>
          <p className="mt-2 font-display text-2xl">Close & remove this gym</p>
          <p className="mt-1 max-w-2xl text-sm text-zinc-400">
            If your gym has shut down, remove it from GYM MONITOR. This permanently deletes {form.name}'s
            members, membership requests, payment records, community posts and comments, and it will no
            longer appear in gym search. Members will be notified that the gym has closed. This cannot be undone.
          </p>
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button type="button" variant="outline" className="mt-4 border-red-500/50 text-red-400 hover:bg-red-500/10"
                data-testid="delete-gym-btn">
                <Trash2 size={14} className="mr-1" /> Remove gym
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent className="border-zinc-800 bg-zinc-900">
              <AlertDialogHeader>
                <AlertDialogTitle className="font-display text-2xl">Remove {gym?.name}?</AlertDialogTitle>
                <AlertDialogDescription>
                  This deletes the gym and all of its members, payments and community posts for good.
                  Download your records first if you need them, then type the gym name exactly to confirm.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <div className="flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="outline" className="border-zinc-700"
                  onClick={() => exportCsv("members")} data-testid="dialog-export-members-btn">
                  <Download size={13} className="mr-1" /> Members CSV
                </Button>
                <Button type="button" size="sm" variant="outline" className="border-zinc-700"
                  onClick={() => exportCsv("payments")} data-testid="dialog-export-payments-btn">
                  <Download size={13} className="mr-1" /> Payments CSV
                </Button>
              </div>
              <Input value={confirmName} onChange={(e) => setConfirmName(e.target.value)}
                placeholder={gym?.name} data-testid="delete-gym-confirm-input" className="bg-zinc-950" />
              <AlertDialogFooter>
                <AlertDialogCancel className="border-zinc-700" onClick={() => setConfirmName("")}>Keep my gym</AlertDialogCancel>
                <AlertDialogAction disabled={deleting || confirmName.trim().toLowerCase() !== (gym?.name || "").trim().toLowerCase()}
                  onClick={deleteGym} data-testid="confirm-delete-gym-btn"
                  className="bg-red-500 text-white hover:bg-red-600">
                  {deleting ? "Removing..." : "Remove permanently"}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      )}
    </form>
  );
}
