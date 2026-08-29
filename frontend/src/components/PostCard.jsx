import { useState } from "react";
import { toast } from "sonner";
import { Heart, MessageCircle, CheckCircle2, Flag, Megaphone, ShieldCheck, Pin } from "lucide-react";
import { api, fileUrl, fmtDate } from "@/lib/api";
import { StatusBadge } from "@/components/Common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function PostCard({ post, onChange, showGym = false }) {
  const [comments, setComments] = useState(null);
  const [text, setText] = useState("");
  const announcement = post.post_type === "announcement";

  const toggle = async (kind) => {
    const { data } = await api.post(`/posts/${post.post_id}/${kind}`);
    onChange(data);
  };

  const loadComments = async () => {
    const { data } = await api.get(`/posts/${post.post_id}/comments`);
    setComments(data);
  };

  const addComment = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    const { data } = await api.post(`/posts/${post.post_id}/comments`, { comment: text });
    setComments([...(comments || []), data]);
    setText("");
    onChange({ ...post, comment_count: post.comment_count + 1 });
  };

  return (
    <div className={`card-surface p-5 ${post.pinned ? "border-[#ccff00] ring-1 ring-[#ccff00]/30" : announcement ? "border-[#ccff00]/40" : ""}`} data-testid="community-post">
      {post.pinned && (
        <p className="mb-3 flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-[0.2em] text-[#ccff00]" data-testid="pinned-label">
          <Pin size={11} /> Pinned notice
        </p>
      )}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center overflow-hidden rounded-full bg-zinc-800 text-sm font-bold">
            {post.author?.profile_photo
              ? <img src={fileUrl(post.author.profile_photo)} alt="" className="h-full w-full object-cover" />
              : (post.author?.name || "?")[0]}
          </div>
          <div>
            <p className="flex items-center gap-1.5 font-semibold">
              {post.author?.name}
              {post.author_role === "admin" && (
                <span className="flex items-center gap-1 rounded bg-[#ccff00]/15 px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#ccff00]" data-testid="owner-badge">
                  <ShieldCheck size={10} /> Gym Owner
                </span>
              )}
            </p>
            <p className="text-xs text-zinc-500">
              {fmtDate(post.created_at)} · {post.category}
              {showGym && post.gym_name ? ` · ${post.gym_name}` : ""}
            </p>
          </div>
        </div>
        {announcement ? (
          <span className="flex items-center gap-1 rounded-md border border-[#ccff00]/30 bg-[#ccff00]/10 px-2 py-0.5 text-xs font-semibold text-[#ccff00]" data-testid="announcement-badge">
            <Megaphone size={12} /> NOTICE
          </span>
        ) : (
          <StatusBadge status={post.status} testId="post-status-badge" />
        )}
      </div>

      <p className="mt-4 font-display text-2xl leading-tight" data-testid="post-title">{post.title}</p>
      <p className="mt-1 text-sm text-zinc-300">{post.description}</p>
      {post.image && <img src={fileUrl(post.image)} alt="post" className="mt-3 max-h-80 w-full rounded-md object-cover" />}
      {post.admin_response && (
        <p className="mt-3 rounded-md border border-[#ccff00]/20 bg-[#ccff00]/5 p-3 text-sm text-[#ccff00]">
          Gym response: {post.admin_response}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-zinc-800 pt-3 text-xs">
        <button onClick={() => toggle("like")} data-testid="like-btn"
          className={`flex items-center gap-1.5 ${post.liked_by_me ? "text-[#ccff00]" : "text-zinc-400"}`}>
          <Heart size={16} fill={post.liked_by_me ? "#ccff00" : "none"} /> {post.like_count}
        </button>
        <button onClick={() => (comments ? setComments(null) : loadComments())} data-testid="comment-btn"
          className="flex items-center gap-1.5 text-zinc-400">
          <MessageCircle size={16} /> {post.comment_count}
        </button>
        {!announcement && (
          <button onClick={() => toggle("confirm")} data-testid="confirm-btn"
            className={`flex items-center gap-1.5 ${post.confirmed_by_me ? "text-green-400" : "text-zinc-400"}`}>
            <CheckCircle2 size={16} /> Confirm ({post.confirm_count})
          </button>
        )}
        <button onClick={() => api.post(`/posts/${post.post_id}/report`).then(() => toast.success("Reported to admin"))}
          data-testid="report-btn" className="flex items-center gap-1.5 text-zinc-500">
          <Flag size={14} /> Report
        </button>
      </div>

      {comments && (
        <div className="mt-3 space-y-2" data-testid="comments-section">
          {comments.length === 0 && <p className="text-xs text-zinc-500">No comments yet</p>}
          {comments.map((c) => (
            <div key={c.comment_id} className="rounded-md bg-zinc-950 p-2.5 text-sm" data-testid="comment-row">
              <p className="text-xs font-semibold text-zinc-300">{c.author?.name}</p>
              <p className="text-zinc-400">{c.comment}</p>
            </div>
          ))}
          <form onSubmit={addComment} className="flex gap-2">
            <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Write a comment"
              data-testid="comment-input" className="bg-zinc-950" />
            <Button type="submit" size="sm" className="bg-[#ccff00] text-black" data-testid="comment-submit-btn">Post</Button>
          </form>
        </div>
      )}
    </div>
  );
}
