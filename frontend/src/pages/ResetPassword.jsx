import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, apiError } from "@/lib/api";
import { AuthShell } from "@/pages/Login";

export default function ResetPassword() {
  const [params] = useSearchParams();
  const [token, setToken] = useState(params.get("token") || "");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post("/auth/reset-password", { token, password });
      toast.success("Password updated. Please sign in.");
      navigate("/login", { replace: true });
    } catch (e2) { toast.error(apiError(e2)); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Set new password" subtitle="Choose a strong password of at least 6 characters">
      <form onSubmit={submit} className="space-y-4">
        <div><Label>Reset token</Label>
          <Input required value={token} onChange={(e) => setToken(e.target.value)}
            data-testid="reset-token-input" className="mt-1 bg-zinc-950" /></div>
        <div><Label>New password</Label>
          <Input type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)}
            data-testid="reset-password-input" className="mt-1 bg-zinc-950" /></div>
        <Button type="submit" disabled={busy} data-testid="reset-submit-btn" className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]">
          {busy ? "Updating..." : "Update password"}
        </Button>
      </form>
    </AuthShell>
  );
}
