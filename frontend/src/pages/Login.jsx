import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Logo } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";
import { apiError } from "@/lib/api";

export const AuthShell = ({ title, subtitle, children }) => (
  <div className="grid min-h-screen place-items-center bg-[#09090b] px-4 py-10">
    <div className="w-full max-w-md fade-up">
      <div className="mb-6 flex justify-center"><Logo /></div>
      <div className="card-surface p-6">
        <h1 className="font-display text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-zinc-400">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </div>
    </div>
  </div>
);

export const googleLogin = () => {
  // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
  const redirectUrl = window.location.origin + "/home";
  window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
};

export default function Login() {
  const [mode, setMode] = useState("email");
  const [role, setRole] = useState("user");
  const [form, setForm] = useState({ email: "", phone: "", password: "" });
  const [busy, setBusy] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = mode === "email"
        ? { email: form.email, password: form.password }
        : { phone: form.phone, password: form.password };
      const user = await login(payload);
      if (user.role !== role) {
        toast.warning(
          user.role === "admin"
            ? "This is a gym owner account — opening your owner dashboard."
            : "This is a member account — opening your member home."
        );
      } else {
        toast.success(`Welcome back, ${user.name}`);
      }
      navigate(user.role === "admin" ? "/admin" : "/home", { replace: true });
    } catch (e2) {
      toast.error(apiError(e2));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Sign in" subtitle="Choose how you use GYM MONITOR, then sign in">
      <div className="mb-4 grid grid-cols-2 gap-2">
        {[{ v: "user", l: "Gym Member" }, { v: "admin", l: "Gym Owner" }].map((r) => (
          <button key={r.v} type="button" onClick={() => setRole(r.v)} data-testid={`login-role-${r.v}-btn`}
            className={`rounded-md border px-3 py-2 text-sm font-semibold ${
              role === r.v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{r.l}</button>
        ))}
      </div>
      <div className="mb-4 flex rounded-md border border-zinc-800 p-1">
        {["email", "phone"].map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            data-testid={`login-mode-${m}`}
            className={`flex-1 rounded px-3 py-1.5 text-xs font-semibold uppercase tracking-wide ${
              mode === m ? "bg-[#ccff00] text-black" : "text-zinc-400"
            }`}
          >
            {m}
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="space-y-4">
        {mode === "email" ? (
          <div>
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" required data-testid="login-email-input"
              value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="mt-1 bg-zinc-950" placeholder="owner@fitzone.in" />
          </div>
        ) : (
          <div>
            <Label htmlFor="phone">Phone number</Label>
            <Input id="phone" required data-testid="login-phone-input"
              value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })}
              className="mt-1 bg-zinc-950" placeholder="9800000001" />
          </div>
        )}
        <div>
          <Label htmlFor="password">Password</Label>
          <Input id="password" type="password" required data-testid="login-password-input"
            value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="mt-1 bg-zinc-950" />
        </div>
        <Button type="submit" disabled={busy} data-testid="login-submit-btn"
          className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]">
          {busy ? "Signing in..." : "Sign in"}
        </Button>
      </form>
      <Button variant="outline" onClick={googleLogin} data-testid="google-login-btn"
        className="mt-3 w-full border-zinc-700">
        Continue with Google
      </Button>
      <div className="mt-4 flex justify-between text-sm">
        <Link to="/forgot-password" className="text-zinc-400 hover:text-[#ccff00]" data-testid="forgot-password-link">
          Forgot password?
        </Link>
        <Link to={role === "admin" ? "/register?role=admin" : "/register"} className="text-[#ccff00]" data-testid="register-link">
          {role === "admin" ? "Register your gym" : "Create member account"}
        </Link>
      </div>
    </AuthShell>
  );
}
