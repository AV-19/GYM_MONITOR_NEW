import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, apiError } from "@/lib/api";
import { AuthShell } from "@/pages/Login";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post("/auth/forgot-password", { email });
      setSent(true);
      toast.success("Reset link sent to your email");
    } catch (e2) { toast.error(apiError(e2)); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Forgot password" subtitle="We'll email you a secure reset link">
      {sent ? (
        <div className="space-y-4" data-testid="forgot-success">
          <p className="text-sm text-zinc-300">
            If an account exists for {email}, a reset link is on its way. The link expires in 1 hour.
          </p>
          <Link to="/login"><Button className="w-full bg-[#ccff00] text-black">Back to sign in</Button></Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <div><Label>Email</Label>
            <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
              data-testid="forgot-email-input" className="mt-1 bg-zinc-950" /></div>
          <Button type="submit" disabled={busy} data-testid="forgot-submit-btn" className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]">
            {busy ? "Sending..." : "Send reset link"}
          </Button>
          <Link to="/login" className="block text-center text-sm text-zinc-400">Back to sign in</Link>
        </form>
      )}
    </AuthShell>
  );
}
