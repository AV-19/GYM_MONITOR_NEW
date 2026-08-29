import { useEffect, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, Trash2, CheckCircle2, MessageSquare } from "lucide-react";
import { api, apiError, fileUrl, fmtDate } from "@/lib/api";
import { Skeleton, Empty, StatusBadge } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import PostComposer from "@/components/PostComposer";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const STATUSES = [["", "All"], ["open", "Open"], ["in_progress", "In Progress"], ["resolved", "Resolved"]];

export default function Issues() {
  const { gymId } = useGym();
  const [rows, setRows] = useState(null);
  const [filter, setFilter] = useState("");
  const [responses, setResponses] = useState({});
  const [comments, setComments] = useState({});

  const load = () => {
    if (!gymId) return setRows([]);
    setRows(null);
    api.get(`/admin/gyms/${gymId}/issues`, { params: { status: filter } }).then(({ data }) => setRows(data));
  };
  useEffect(load, [gymId, filter]); // eslint-disable-line

  const setStatus = async (post, status) => {
    try {
      await api.patch(`/admin/posts/${post.post_id}/status`, { status, response: responses[post.post_id] || null });
      toast.success(`Marked ${status.replace("_", " ")}`);
      load();
    } catch (e) { toast.error(apiError(e)); }
  };

  const remove = async (post) => {
    if (!window.confirm("Delete this post?")) return;
    await api.delete(`/admin/posts/${post.post_id}`);
    toast.success("Post deleted");
    load();
  };

  const loadComments = async (post) => {
    const { data } = await api.get(`/posts/${post.post_id}/comments`);
    setComments({ ...comments, [post.post_id]: data });
  };

  return (
    <div className="space-y-5" data-testid="admin-issues-page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="overline">Community</p>
          <h1 className="font-display text-4xl">Issues & notices</h1>
        </div>
        {gymId && (
          <PostComposer gymId={gymId} mode="announcement" testId="admin-new-notice-btn"
            triggerLabel="Post notice to members" onCreated={load} />
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        {STATUSES.map(([v, l]) => (
          <button key={v || "all"} onClick={() => setFilter(v)} data-testid={`issue-filter-${v || "all"}`}
            className={`rounded-md border px-3 py-1.5 text-xs font-semibold uppercase ${
              filter === v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{l}</button>
        ))}
      </div>

      {rows === null ? <Skeleton className="h-56" /> : rows.length === 0 ? (
        <Empty icon={AlertTriangle} title="No issues reported" subtitle="Member-reported gym problems will appear here." testId="issues-empty" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="issues-list">
          {rows.map((p) => (
            <div key={p.post_id} className="card-surface p-5" data-testid="issue-card">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-display text-2xl leading-none">{p.title}</p>
                  <p className="mt-1 text-xs text-zinc-500">
                    {p.author?.name} · {p.category} · {fmtDate(p.created_at)} · {p.confirm_count} confirmations · {p.like_count} likes
                  </p>
                </div>
                {p.post_type === "announcement"
                  ? <span data-testid="announcement-badge"><StatusBadge status="NOTICE" testId="issue-status-badge" /></span>
                  : <StatusBadge status={p.status} testId="issue-status-badge" />}
              </div>
              <p className="mt-3 text-sm text-zinc-300">{p.description}</p>
              {p.image && <img src={fileUrl(p.image)} alt="issue" className="mt-3 max-h-56 w-full rounded-md object-cover" />}
              {p.admin_response && <p className="mt-3 rounded-md border border-[#ccff00]/20 bg-[#ccff00]/5 p-2.5 text-sm text-[#ccff00]">Your response: {p.admin_response}</p>}

              <Input placeholder="Add a response (optional)" value={responses[p.post_id] || ""}
                onChange={(e) => setResponses({ ...responses, [p.post_id]: e.target.value })}
                data-testid="issue-response-input" className="mt-3 bg-zinc-950" />

              <div className="mt-3 flex flex-wrap gap-2">
                <Button size="sm" variant="outline" className="border-zinc-700" onClick={() => setStatus(p, "open")} data-testid="issue-open-btn">Open</Button>
                <Button size="sm" variant="outline" className="border-amber-500/40 text-amber-400" onClick={() => setStatus(p, "in_progress")} data-testid="issue-progress-btn">In Progress</Button>
                <Button size="sm" className="bg-[#ccff00] text-black" onClick={() => setStatus(p, "resolved")} data-testid="issue-resolve-btn">
                  <CheckCircle2 size={14} className="mr-1" /> Resolved
                </Button>
                <Button size="sm" variant="ghost" onClick={() => loadComments(p)} data-testid="issue-comments-btn">
                  <MessageSquare size={14} className="mr-1" /> {p.comment_count}
                </Button>
                <Button size="sm" variant="ghost" className="text-red-400" onClick={() => remove(p)} data-testid="issue-delete-btn"><Trash2 size={14} /></Button>
              </div>

              {comments[p.post_id] && (
                <div className="mt-3 space-y-2" data-testid="issue-comments">
                  {comments[p.post_id].length === 0 && <p className="text-xs text-zinc-500">No comments</p>}
                  {comments[p.post_id].map((c) => (
                    <div key={c.comment_id} className="rounded-md bg-zinc-950 p-2 text-sm">
                      <span className="font-semibold text-zinc-300">{c.author?.name}: </span>
                      <span className="text-zinc-400">{c.comment}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
