import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { apiError, uploadImage, fileUrl } from "@/lib/api";
import { AuthShell, googleLogin } from "@/pages/Login";

export default function Register() {
  const [params] = useSearchParams();
  const [form, setForm] = useState({
    name: "", email: "", phone: "", password: "", dob: "", gender: "",
    role: params.get("role") === "admin" ? "admin" : "user", profile_photo: null,
  });
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState({});
  const { register } = useAuth();
  const navigate = useNavigate();
  const set = (k) => (e) => {
    setForm({ ...form, [k]: e.target.value });
    setErrors((prev) => ({ ...prev, [k]: undefined }));
  };

  const validate = () => {
    const next = {};
    if (form.name.trim().length < 2) next.name = "Enter your full name";
    if (!/^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(form.email.trim()))
      next.email = "Enter a valid email, for example name@gmail.com";
    if (form.phone.replace(/\D/g, "").length < 10) next.phone = "Enter a valid 10-digit phone number";
    if (form.password.length < 6) next.password = "Password must be at least 6 characters";
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const onPhoto = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      toast.info("Uploading photo...");
      const url = await uploadImage(file);
      setForm((f) => ({ ...f, profile_photo: url }));
      toast.success("Photo uploaded");
    } catch (err) { toast.error(apiError(err)); }
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!validate()) {
      toast.error("Please fix the highlighted fields");
      return;
    }
    setBusy(true);
    try {
      const user = await register({
        ...form,
        name: form.name.trim(),
        email: form.email.trim().toLowerCase(),
        phone: form.phone.replace(/[^\d+]/g, ""),
        dob: form.dob || null,
        gender: form.gender || null,
      });
      toast.success("Account created");
      navigate(user.role === "admin" ? "/admin/gym" : "/home", { replace: true });
    } catch (e2) {
      toast.error(apiError(e2));
    } finally { setBusy(false); }
  };

  const Err = ({ field }) =>
    errors[field] ? (
      <p className="mt-1 text-xs text-red-400" data-testid={`register-${field}-error`}>{errors[field]}</p>
    ) : null;

  return (
    <AuthShell title="Create account" subtitle="Join as a member or register as a gym owner">
      <div className="mb-4 grid grid-cols-2 gap-2">
        {[{ v: "user", l: "I'm a member" }, { v: "admin", l: "I own a gym" }].map((r) => (
          <button key={r.v} onClick={() => setForm({ ...form, role: r.v })} data-testid={`role-${r.v}-btn`}
            className={`rounded-md border px-3 py-2 text-sm font-semibold ${
              form.role === r.v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{r.l}</button>
        ))}
      </div>
      <form onSubmit={submit} noValidate className="space-y-3">
        <div><Label>Full name</Label>
          <Input required data-testid="register-name-input" value={form.name} onChange={set("name")} className="mt-1 bg-zinc-950" />
          <Err field="name" /></div>
        <div><Label>Email</Label>
          <Input type="email" required data-testid="register-email-input" value={form.email} onChange={set("email")}
            placeholder="name@gmail.com" className="mt-1 bg-zinc-950" />
          <Err field="email" /></div>
        <div><Label>Phone number</Label>
          <Input required data-testid="register-phone-input" value={form.phone} onChange={set("phone")}
            placeholder="9876543210" inputMode="tel" className="mt-1 bg-zinc-950" />
          <Err field="phone" /></div>
        <div><Label>Password</Label>
          <Input type="password" required minLength={6} data-testid="register-password-input" value={form.password} onChange={set("password")}
            placeholder="At least 6 characters" className="mt-1 bg-zinc-950" />
          <Err field="password" /></div>
        <div className="grid grid-cols-2 gap-3">
          <div><Label>Date of birth</Label>
            <Input type="date" data-testid="register-dob-input" value={form.dob} onChange={set("dob")} className="mt-1 bg-zinc-950" /></div>
          <div><Label>Gender</Label>
            <select value={form.gender} onChange={set("gender")} data-testid="register-gender-select"
              className="mt-1 h-10 w-full rounded-md border border-zinc-800 bg-zinc-950 px-3 text-sm">
              <option value="">Select</option><option value="male">Male</option>
              <option value="female">Female</option><option value="other">Other</option>
            </select></div>
        </div>
        <div><Label>Profile photo (optional)</Label>
          <Input type="file" accept="image/*" onChange={onPhoto} data-testid="register-photo-input" className="mt-1 bg-zinc-950" />
          {form.profile_photo && <img src={fileUrl(form.profile_photo)} alt="preview" className="mt-2 h-16 w-16 rounded-md object-cover" />}
        </div>
        {form.role === "admin" && (
          <p className="rounded-md border border-zinc-800 bg-zinc-950 p-3 text-xs text-zinc-400">
            Gym owner accounts can create and manage their own gyms. You will be taken to the gym profile
            setup right after signing up.
          </p>
        )}
        <Button type="submit" disabled={busy} data-testid="register-submit-btn"
          className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]">
          {busy ? "Creating..." : "Create account"}
        </Button>
      </form>
      <Button variant="outline" onClick={googleLogin} data-testid="google-register-btn" className="mt-3 w-full border-zinc-700">
        Continue with Google
      </Button>
      <p className="mt-4 text-center text-sm text-zinc-400">
        Already have an account? <Link to="/login" className="text-[#ccff00]" data-testid="login-link">Sign in</Link>
      </p>
    </AuthShell>
  );
}
