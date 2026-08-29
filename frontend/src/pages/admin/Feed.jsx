import { useEffect, useState } from "react";
import { Rss } from "lucide-react";
import { api } from "@/lib/api";
import { Skeleton, Empty } from "@/components/Common";
import { useGym } from "@/components/AdminLayout";
import PostCard from "@/components/PostCard";
import PostComposer from "@/components/PostComposer";

export default function Feed() {
  const { gymId, gym } = useGym();
  const [posts, setPosts] = useState(null);

  const load = () => {
    if (!gymId) return setPosts([]);
    setPosts(null);
    api.get(`/gyms/${gymId}/posts`).then(({ data }) => setPosts(data)).catch(() => setPosts([]));
  };
  useEffect(load, [gymId]); // eslint-disable-line

  const update = (updated) =>
    setPosts((ps) => ps.map((p) => (p.post_id === updated.post_id ? { ...p, ...updated } : p)));

  return (
    <div className="space-y-5" data-testid="admin-feed-page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="overline">Gym feed</p>
          <h1 className="font-display text-4xl">What's happening</h1>
        </div>
        {gymId && (
          <PostComposer gymId={gymId} mode="announcement" testId="admin-feed-notice-btn"
            triggerLabel="Post notice" onCreated={load} />
        )}
      </div>

      {gym && <p className="text-xs text-zinc-500">Everything your members see for {gym.name}</p>}

      {posts === null ? (
        <div className="space-y-4">{[1, 2].map((i) => <Skeleton key={i} className="h-44" />)}</div>
      ) : posts.length === 0 ? (
        <Empty icon={Rss} title="No posts yet"
          subtitle="Post a notice to your members, or wait for members to report gym issues."
          testId="admin-feed-empty" />
      ) : (
        <div className="space-y-4" data-testid="admin-feed">
          {posts.map((p) => <PostCard key={p.post_id} post={p} onChange={update} />)}
        </div>
      )}
    </div>
  );
}
