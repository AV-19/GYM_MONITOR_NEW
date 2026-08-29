import { useEffect, useState, createContext, useContext } from "react";
import { NavLink, Outlet, useNavigate, Link } from "react-router-dom";
import {
  LayoutDashboard, UserPlus, Users, Wallet, AlertTriangle, BarChart3, Building2, LogOut, Menu, Rss,
} from "lucide-react";
import { Logo, Skeleton } from "@/components/Common";
import NotificationBell from "@/components/NotificationBell";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const GymCtx = createContext(null);
export const useGym = () => useContext(GymCtx);

const items = [
  { to: "/admin", label: "Dashboard", icon: LayoutDashboard, id: "admin-nav-dashboard", end: true },
  { to: "/admin/feed", label: "Feed", icon: Rss, id: "admin-nav-feed" },
  { to: "/admin/requests", label: "Requests", icon: UserPlus, id: "admin-nav-requests" },
  { to: "/admin/members", label: "Members", icon: Users, id: "admin-nav-members" },
  { to: "/admin/payments", label: "Payments", icon: Wallet, id: "admin-nav-payments" },
  { to: "/admin/issues", label: "Issues", icon: AlertTriangle, id: "admin-nav-issues" },
  { to: "/admin/reports", label: "Reports", icon: BarChart3, id: "admin-nav-reports" },
  { to: "/admin/gym", label: "Gym Profile", icon: Building2, id: "admin-nav-gym" },
];

export default function AdminLayout() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [gyms, setGyms] = useState(null);
  const [gymId, setGymId] = useState(localStorage.getItem("gm_gym") || "");
  const [open, setOpen] = useState(false);

  useEffect(() => {
    api.get("/admin/gyms").then(({ data }) => {
      setGyms(data);
      if (data.length && !data.find((g) => g.gym_id === gymId)) {
        setGymId(data[0].gym_id);
        localStorage.setItem("gm_gym", data[0].gym_id);
      }
    }).catch(() => setGyms([]));
  }, []); // eslint-disable-line

  const selectGym = (id) => {
    setGymId(id);
    localStorage.setItem("gm_gym", id);
  };

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  const gym = gyms?.find((g) => g.gym_id === gymId) || null;

  return (
    <GymCtx.Provider value={{ gyms: gyms || [], gym, gymId, selectGym, reloadGyms: () => api.get("/admin/gyms").then(({ data }) => setGyms(data)) }}>
      <div className="min-h-screen bg-[#09090b] md:flex">
        <aside className={`fixed inset-y-0 left-0 z-50 w-64 border-r border-zinc-800 bg-zinc-950 p-4 transition-transform md:static md:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
          <Link to="/admin" onClick={() => setOpen(false)} data-testid="logo-home-link"
            className="inline-block transition-opacity hover:opacity-80">
            <Logo size="text-xl" />
          </Link>
          <div className="mt-6 space-y-1">
            {items.map((i) => (
              <NavLink
                key={i.to}
                to={i.to}
                end={i.end}
                onClick={() => setOpen(false)}
                data-testid={i.id}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-semibold transition-colors ${
                    isActive ? "bg-[#ccff00] text-black" : "text-zinc-400 hover:bg-zinc-900 hover:text-white"
                  }`
                }
              >
                <i.icon size={18} /> {i.label}
              </NavLink>
            ))}
            <button
              onClick={onLogout}
              data-testid="admin-logout-btn"
              className="flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-sm font-semibold text-zinc-400 hover:bg-zinc-900 hover:text-red-400"
            >
              <LogOut size={18} /> Logout
            </button>
          </div>
        </aside>

        <div className="flex-1">
          <header className="sticky top-0 z-40 glass-nav border-b border-zinc-800">
            <div className="flex items-center justify-between gap-3 px-4 py-3">
              <button className="md:hidden" onClick={() => setOpen(!open)} data-testid="admin-menu-toggle">
                <Menu size={22} />
              </button>
              <div className="min-w-0 flex-1">
                {gyms === null ? (
                  <Skeleton className="h-8 w-40" />
                ) : gyms.length > 1 ? (
                  <select
                    value={gymId}
                    onChange={(e) => selectGym(e.target.value)}
                    data-testid="gym-switcher"
                    className="max-w-[240px] rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm font-semibold"
                  >
                    {gyms.map((g) => <option key={g.gym_id} value={g.gym_id}>{g.name}</option>)}
                  </select>
                ) : (
                  <p className="truncate font-display text-xl" data-testid="admin-gym-name">{gym?.name || "No gym yet"}</p>
                )}
              </div>
              <NotificationBell />
            </div>
          </header>
          <main className="p-4 md:p-6 fade-up">
            <Outlet />
          </main>
        </div>
      </div>
    </GymCtx.Provider>
  );
}
