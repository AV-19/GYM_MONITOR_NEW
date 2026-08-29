import { Dumbbell } from "lucide-react";

export const Logo = ({ size = "text-2xl" }) => (
  <div className="flex items-center gap-2" data-testid="app-logo">
    <span className="grid h-9 w-9 place-items-center rounded-md bg-[#ccff00] text-black">
      <Dumbbell size={20} strokeWidth={2.5} />
    </span>
    <span className={`font-display ${size} leading-none`}>
      GYM <span className="text-[#ccff00]">MONITOR</span>
    </span>
  </div>
);

const MAP = {
  ACTIVE: "bg-[#ccff00]/15 text-[#ccff00] border-[#ccff00]/30",
  "EXPIRING SOON": "bg-amber-500/15 text-amber-400 border-amber-500/30",
  "PAYMENT DUE": "bg-orange-500/15 text-orange-400 border-orange-500/30",
  EXPIRED: "bg-red-500/15 text-red-400 border-red-500/30",
  SUSPENDED: "bg-zinc-500/15 text-zinc-300 border-zinc-500/30",
  PAID: "bg-green-500/15 text-green-400 border-green-500/30",
  DUE: "bg-orange-500/15 text-orange-400 border-orange-500/30",
  OVERDUE: "bg-red-500/15 text-red-400 border-red-500/30",
  PENDING: "bg-blue-500/15 text-blue-400 border-blue-500/30",
  ACCEPTED: "bg-green-500/15 text-green-400 border-green-500/30",
  REJECTED: "bg-red-500/15 text-red-400 border-red-500/30",
  OPEN: "bg-red-500/15 text-red-400 border-red-500/30",
  "IN PROGRESS": "bg-amber-500/15 text-amber-400 border-amber-500/30",
  RESOLVED: "bg-green-500/15 text-green-400 border-green-500/30",
  NOTICE: "bg-[#ccff00]/15 text-[#ccff00] border-[#ccff00]/30",
};

export const StatusBadge = ({ status, testId }) => {
  const label = String(status || "").replace(/_/g, " ").toUpperCase();
  return (
    <span
      data-testid={testId}
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-semibold tracking-wide ${
        MAP[label] || "bg-zinc-800 text-zinc-300 border-zinc-700"
      }`}
    >
      {label}
    </span>
  );
};

export const Empty = ({ icon: Icon, title, subtitle, action, testId }) => (
  <div className="card-surface flex flex-col items-center gap-3 px-6 py-14 text-center" data-testid={testId}>
    {Icon && <Icon className="text-zinc-600" size={40} />}
    <p className="font-display text-2xl">{title}</p>
    {subtitle && <p className="max-w-sm text-sm text-zinc-400">{subtitle}</p>}
    {action}
  </div>
);

export const Skeleton = ({ className = "h-24" }) => (
  <div className={`animate-pulse rounded-md bg-zinc-800/70 ${className}`} />
);

export const StatCard = ({ label, value, sub, tone = "default", testId, icon: Icon }) => (
  <div className="card-surface p-4 transition-colors hover:border-zinc-700" data-testid={testId}>
    <div className="flex items-start justify-between">
      <p className="overline">{label}</p>
      {Icon && <Icon size={16} className="text-zinc-500" />}
    </div>
    <p
      className={`mt-2 font-display text-4xl leading-none ${
        tone === "primary" ? "text-[#ccff00]" : tone === "danger" ? "text-red-400" : tone === "warn" ? "text-amber-400" : "text-white"
      }`}
    >
      {value}
    </p>
    {sub && <p className="mt-1 text-xs text-zinc-500">{sub}</p>}
  </div>
);
