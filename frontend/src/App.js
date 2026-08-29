import { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import UserLayout from "@/components/UserLayout";
import AdminLayout from "@/components/AdminLayout";
import Landing from "@/pages/Landing";
import Login from "@/pages/Login";
import Register from "@/pages/Register";
import ForgotPassword from "@/pages/ForgotPassword";
import ResetPassword from "@/pages/ResetPassword";
import Home from "@/pages/Home";
import GymDetail from "@/pages/GymDetail";
import JoinGym from "@/pages/JoinGym";
import MyGym from "@/pages/MyGym";
import Payments from "@/pages/Payments";
import Community from "@/pages/Community";
import Profile from "@/pages/Profile";
import AdminDashboard from "@/pages/admin/Dashboard";
import AdminFeed from "@/pages/admin/Feed";
import AdminRequests from "@/pages/admin/Requests";
import AdminMembers from "@/pages/admin/Members";
import AdminPayments from "@/pages/admin/AdminPayments";
import AdminIssues from "@/pages/admin/Issues";
import AdminReports from "@/pages/admin/Reports";
import AdminGymProfile from "@/pages/admin/GymProfile";
import "@/index.css";

const Loading = () => (
  <div className="grid min-h-screen place-items-center bg-[#09090b]">
    <div className="h-10 w-10 animate-spin rounded-full border-2 border-zinc-700 border-t-[#ccff00]" />
  </div>
);

function AuthCallback() {
  const { applyAuth } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (done) return;
    setDone(true);
    const sessionId = new URLSearchParams(location.hash.replace("#", "")).get("session_id");
    (async () => {
      try {
        const { data } = await api.post("/auth/session", { session_id: sessionId });
        const user = applyAuth(data);
        window.history.replaceState(null, "", window.location.pathname);
        navigate(user.role === "admin" ? "/admin" : "/home", { replace: true });
      } catch {
        navigate("/login", { replace: true });
      }
    })();
  }, [done]); // eslint-disable-line

  return <Loading />;
}

function Protected({ role, children }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) return <Navigate to={user.role === "admin" ? "/admin" : "/home"} replace />;
  return children;
}

function AppRouter() {
  const location = useLocation();
  if (location.hash?.includes("session_id=")) return <AuthCallback />;
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />

      <Route element={<Protected role="user"><UserLayout /></Protected>}>
        <Route path="/home" element={<Home />} />
        <Route path="/gyms/:gymId" element={<GymDetail />} />
        <Route path="/gyms/:gymId/join" element={<JoinGym />} />
        <Route path="/my-gym" element={<MyGym />} />
        <Route path="/community" element={<Community />} />
        <Route path="/payments" element={<Payments />} />
        <Route path="/profile" element={<Profile />} />
      </Route>

      <Route element={<Protected role="admin"><AdminLayout /></Protected>}>
        <Route path="/admin" element={<AdminDashboard />} />
        <Route path="/admin/feed" element={<AdminFeed />} />
        <Route path="/admin/requests" element={<AdminRequests />} />
        <Route path="/admin/members" element={<AdminMembers />} />
        <Route path="/admin/payments" element={<AdminPayments />} />
        <Route path="/admin/issues" element={<AdminIssues />} />
        <Route path="/admin/reports" element={<AdminReports />} />
        <Route path="/admin/gym" element={<AdminGymProfile />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRouter />
        <Toaster position="top-center" theme="dark" richColors />
      </AuthProvider>
    </BrowserRouter>
  );
}
