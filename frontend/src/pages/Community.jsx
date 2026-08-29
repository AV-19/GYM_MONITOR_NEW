import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Users2 } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { Skeleton, Empty } from "@/components/Common";
import PostCard from "@/components/PostCard";
import PostComposer from "@/components/PostComposer";

export default function Community() {
  const [gyms, setGyms] = useState([]);
  const [gymId, setGymId] = useState("");
  const [posts, setPosts] = useState(null);

  useEffect(() => {
    api.get("/me/memberships").then(({ data }) => {
      setGyms(data);
      if (data.length) setGymId(data[0].gym_id);
      else setPosts([]);
    }).catch((e) => toast.error(apiError(e)));
  }, []);

  useEffect(() => {
    if (!gymId) return;
    setPosts(null);
    api.get(`/gyms/${gymId}/posts`).then(({ data }) => setPosts(data)).catch(() => setPosts([]));
  }, [gymId]);

  const update = (updated) =>
    setPosts((ps) => ps.map((p) => (p.post_id === updated.post_id ? { ...p, ...updated } : p)));

  return (
    <div className="space-y-6" data-testid="community-page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="overline">Gym community</p>
          <h1 className="font-display text-4xl sm:text-5xl">Report & track issues</h1>
        </div>
        {gyms.length > 0 && (
          <PostComposer gymId={gymId} onCreated={(p) => setPosts([p, ...(posts || [])])} />
        )}
      </div>

      {gyms.length > 1 && (
        <select value={gymId} onChange={(e) => setGymId(e.target.value)} data-testid="community-gym-select"
          className="rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm">
          {gyms.map((m) => <option key={m.gym_id} value={m.gym_id}>{m.gym?.name}</option>)}
        </select>
      )}

      {posts === null ? (
        <div className="space-y-4">{[1, 2].map((i) => <Skeleton key={i} className="h-40" />)}</div>
      ) : gyms.length === 0 ? (
        <Empty icon={Users2} title="Join a gym first" subtitle="The community feed is only visible to members of a gym." testId="community-empty" />
      ) : posts.length === 0 ? (
        <Empty icon={Users2} title="No posts yet" subtitle="Be the first to report a problem at your gym." testId="community-no-posts" />
      ) : (
        <div className="space-y-4" data-testid="community-feed">
          {posts.map((p) => <PostCard key={p.post_id} post={p} onChange={update} />)}
        </div>
      )}
    </div>
  );
}
