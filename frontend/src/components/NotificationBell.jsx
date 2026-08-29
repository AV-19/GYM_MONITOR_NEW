import { useEffect, useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { api, fmtDate } from "@/lib/api";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Button } from "@/components/ui/button";

export default function NotificationBell() {
  const [data, setData] = useState({ items: [], unread: 0 });
  const [open, setOpen] = useState(false);

  const load = async () => {
    try {
      const res = await api.get("/notifications");
      setData(res.data);
    } catch { /* ignore */ }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, []);

  const markAll = async () => {
    await api.post("/notifications/read-all");
    load();
  };

  return (
    <Popover open={open} onOpenChange={(o) => { setOpen(o); if (o) load(); }}>
      <PopoverTrigger asChild>
        <button className="relative rounded-md border border-zinc-800 p-2 hover:border-zinc-600" data-testid="notification-bell">
          <Bell size={18} />
          {data.unread > 0 && (
            <span
              className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-[#ccff00] px-1 text-[10px] font-bold text-black"
              data-testid="notification-unread-count"
            >
              {data.unread}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[340px] border-zinc-800 bg-zinc-900 p-0" data-testid="notification-panel">
        <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-3">
          <p className="font-display text-xl">Notifications</p>
          <Button size="sm" variant="ghost" onClick={markAll} data-testid="mark-all-read-btn" className="text-xs text-[#ccff00]">
            <CheckCheck size={14} className="mr-1" /> Mark all read
          </Button>
        </div>
        <div className="max-h-80 overflow-y-auto">
          {data.items.length === 0 && <p className="p-6 text-center text-sm text-zinc-500">No notifications yet</p>}
          {data.items.map((n) => (
            <div
              key={n.notification_id}
              data-testid="notification-item"
              className={`border-b border-zinc-800/60 px-4 py-3 ${n.is_read ? "" : "bg-zinc-800/40"}`}
            >
              <div className="flex items-start gap-2">
                {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-[#ccff00]" />}
                <div>
                  <p className="text-sm font-semibold">{n.title}</p>
                  <p className="mt-0.5 text-xs text-zinc-400">{n.message}</p>
                  <p className="mt-1 text-[10px] text-zinc-600">{fmtDate(n.created_at)}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
