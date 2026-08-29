import { NavLink, Outlet, useNavigate, Link } from "react-router-dom";
import { Home, Dumbbell, Users2, Wallet, User, LogOut } from "lucide-react";
import { Logo } from "@/components/Common";
import NotificationBell from "@/components/NotificationBell";
import { useAuth } from "@/context/AuthContext";

const items = [
  { to: "/home", label: "Home", icon: Home, id: "nav-home" },
  { to: "/my-gym", label: "My Gym", icon: Dumbbell, id: "nav-my-gym" },
  { to: "/community", label: "Community", icon: Users2, id: "nav-community" },
  { to: "/payments", label: "Payments", icon: Wallet, id: "nav-payments" },
  { to: "/profile", label: "Profile", icon: User, id: "nav-profile" },
];

export default function UserLayout() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-[#09090b] pb-24 md:pb-0">
      <header className="sticky top-0 z-40 glass-nav border-b border-zinc-800">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/home" data-testid="logo-home-link" className="transition-opacity hover:opacity-80">
            <Logo />
          </Link>
          <nav className="hidden items-center gap-1 md:flex">
            {items.map((i) => (
              <NavLink
                key={i.to}
                to={i.to}
                data-testid={`${i.id}-desktop`}
                className={({ isActive }) =>
                  `rounded-md px-3 py-2 text-sm font-semibold transition-colors ${
                    isActive ? "bg-[#ccff00]/10 text-[#ccff00]" : "text-zinc-400 hover:text-white"
                  }`
                }
              >
                {i.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <NotificationBell />
            <button
              onClick={onLogout}
              data-testid="logout-btn-header"
              className="hidden rounded-md border border-zinc-800 p-2 text-zinc-400 hover:border-zinc-600 hover:text-white md:block"
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 fade-up">
        <Outlet />
      </main>

      <nav className="fixed bottom-0 left-0 right-0 z-40 glass-nav border-t border-zinc-800 md:hidden">
        <div className="flex">
          {items.map((i) => (
            <NavLink
              key={i.to}
              to={i.to}
              data-testid={i.id}
              className={({ isActive }) =>
                `flex flex-1 flex-col items-center gap-1 py-3 text-[10px] font-semibold uppercase tracking-wide ${
                  isActive ? "text-[#ccff00]" : "text-zinc-500"
                }`
              }
            >
              <i.icon size={20} />
              {i.label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
