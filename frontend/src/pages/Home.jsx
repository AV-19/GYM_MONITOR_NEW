import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, Search, Star, Users, Clock, Rss, LocateFixed } from "lucide-react";
import { api, inr, fileUrl } from "@/lib/api";
import { toast } from "sonner";
import { Skeleton, Empty } from "@/components/Common";
import PostCard from "@/components/PostCard";
import PostComposer from "@/components/PostComposer";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export const GymCard = ({ gym }) => (
  <div className="card-surface overflow-hidden transition-colors hover:border-zinc-600" data-testid="gym-card">
    <div className="relative h-40">
      <img src={fileUrl(gym.cover_image)} alt={gym.name} className="h-full w-full object-cover" />
      <div className="absolute inset-0 bg-gradient-to-t from-zinc-950 via-zinc-950/20 to-transparent" />
      {gym.rating > 0 && (
        <span className="absolute right-3 top-3 flex items-center gap-1 rounded-md bg-black/70 px-2 py-1 text-xs font-bold">
          <Star size={12} className="text-[#ccff00]" fill="#ccff00" /> {gym.rating}
        </span>
      )}
    </div>
    <div className="p-4">
      <p className="font-display text-2xl leading-none" data-testid="gym-card-name">{gym.name}</p>
      <p className="mt-2 flex items-center gap-1 text-xs text-zinc-400"><MapPin size={12} /> {gym.address}</p>
      <p className="mt-2 line-clamp-2 text-sm text-zinc-400">{gym.description}</p>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {(gym.facilities || []).slice(0, 3).map((f) => (
          <span key={f} className="rounded bg-zinc-800 px-2 py-0.5 text-[10px] uppercase tracking-wide text-zinc-300">{f}</span>
        ))}
      </div>
      <div className="mt-3 flex items-center gap-4 text-xs text-zinc-500">
        <span className="flex items-center gap-1"><Clock size={12} /> {gym.opening_hours}</span>
        <span className="flex items-center gap-1"><Users size={12} /> {gym.member_count} members</span>
        {gym.distance_km != null && (
          <span className="flex items-center gap-1 text-[#ccff00]" data-testid="gym-card-distance">
            <LocateFixed size={12} /> {gym.distance_km} km away
          </span>
        )}
      </div>
      <p className="mt-3 text-sm text-zinc-300">
        From <span className="font-display text-xl text-[#ccff00]">{inr(gym.starting_price)}</span>/month
      </p>
      <p className="mt-1 text-xs text-zinc-500">{gym.phone} · {gym.email}</p>
      <div className="mt-4 flex gap-2">
        <Link to={`/gyms/${gym.gym_id}`} className="flex-1">
          <Button variant="outline" className="w-full border-zinc-700" data-testid="view-gym-btn">View Gym</Button>
        </Link>
        <Link to={`/gyms/${gym.gym_id}/join`} className="flex-1">
          <Button className="w-full bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="join-gym-btn">Join Gym</Button>
        </Link>
      </div>
    </div>
  </div>
);

export default function Home() {
  const [gyms, setGyms] = useState(null);
  const [recent, setRecent] = useState([]);
  const [search, setSearch] = useState("");
  const [city, setCity] = useState("");
  const [tab, setTab] = useState("nearby");
  const [coords, setCoords] = useState(null);
  const [locating, setLocating] = useState(false);
  const [radius, setRadius] = useState(25);
  const [view, setView] = useState("feed");
  const [feed, setFeed] = useState(null);
  const [myGyms, setMyGyms] = useState([]);
  const [feedGymId, setFeedGymId] = useState("");

  const load = async (override = {}) => {
    setGyms(null);
    const active = override.coords !== undefined ? override.coords : coords;
    const params = { search, city, sort: tab === "popular" ? "popular" : "" };
    if (active) {
      params.lat = active.lat;
      params.lng = active.lng;
      params.radius = override.radius ?? radius;
    }
    const { data } = await api.get("/gyms", { params });
    setGyms(data);
  };

  const useMyLocation = () => {
    if (!navigator.geolocation) {
      toast.error("Location is not supported on this device");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const next = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        setCoords(next);
        setTab("nearby");
        setLocating(false);
        toast.success("Showing gyms nearest to you");
        load({ coords: next });
      },
      () => {
        setLocating(false);
        toast.error("Could not get your location. Allow location access or search by city.");
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const clearLocation = () => {
    setCoords(null);
    load({ coords: null });
  };

  const loadFeed = async () => {
    const { data } = await api.get("/me/feed");
    setFeed(data);
  };

  useEffect(() => { load(); }, [tab]); // eslint-disable-line
  useEffect(() => { api.get("/me/recently-viewed").then(({ data }) => setRecent(data)).catch(() => {}); }, []);
  useEffect(() => {
    api.get("/me/memberships").then(({ data }) => {
      setMyGyms(data);
      if (data.length) setFeedGymId(data[0].gym_id);
      else setView("discover");
    }).catch(() => setView("discover"));
    loadFeed().catch(() => setFeed([]));
  }, []);

  const updatePost = (updated) =>
    setFeed((ps) => ps.map((p) => (p.post_id === updated.post_id ? { ...p, ...updated } : p)));

  return (
    <div className="space-y-6" data-testid="user-home">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="overline">{view === "feed" ? "Gym feed" : "Discover"}</p>
          <h1 className="font-display text-4xl sm:text-5xl">
            {view === "feed" ? "What's happening" : "Find your gym"}
          </h1>
        </div>
        {view === "feed" && myGyms.length > 0 && (
          <PostComposer gymId={feedGymId} onCreated={(p) => setFeed([p, ...(feed || [])])}
            triggerLabel="Post to gym" testId="home-new-post-btn" />
        )}
      </div>

      <div className="flex gap-2">
        {[{ v: "feed", l: "Feed", icon: Rss }, { v: "discover", l: "Discover Gyms", icon: Search }].map((t) => (
          <button key={t.v} onClick={() => setView(t.v)} data-testid={`home-view-${t.v}`}
            className={`flex items-center gap-1.5 rounded-md border px-4 py-2 text-sm font-semibold ${
              view === t.v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>
            <t.icon size={14} /> {t.l}
          </button>
        ))}
      </div>

      {view === "feed" ? (
        <>
          {myGyms.length > 1 && (
            <select value={feedGymId} onChange={(e) => setFeedGymId(e.target.value)} data-testid="home-post-gym-select"
              className="rounded-md border border-zinc-800 bg-zinc-900 px-3 py-2 text-sm">
              {myGyms.map((m) => <option key={m.gym_id} value={m.gym_id}>Post to {m.gym?.name}</option>)}
            </select>
          )}
          {feed === null ? (
            <div className="space-y-4">{[1, 2].map((i) => <Skeleton key={i} className="h-44" />)}</div>
          ) : feed.length === 0 ? (
            <Empty icon={Rss} title={myGyms.length === 0 ? "Join a gym to see its feed" : "No posts yet"}
              subtitle={myGyms.length === 0
                ? "Once you are a member, gym notices and member posts appear right here."
                : "Your gym owner's notices and member posts will show up here."}
              testId="home-feed-empty"
              action={myGyms.length === 0
                ? <Button className="bg-[#ccff00] text-black" onClick={() => setView("discover")} data-testid="feed-discover-btn">Discover gyms</Button>
                : null} />
          ) : (
            <div className="space-y-4" data-testid="home-feed">
              {feed.map((p) => <PostCard key={p.post_id} post={p} onChange={updatePost} showGym />)}
            </div>
          )}
        </>
      ) : (
        <>
          <form onSubmit={(e) => { e.preventDefault(); load(); }} className="card-surface flex flex-col gap-3 p-4 sm:flex-row">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-zinc-500" />
          <Input placeholder="Search by gym name" value={search} onChange={(e) => setSearch(e.target.value)}
            data-testid="search-gym-input" className="bg-zinc-950 pl-9" />
        </div>
        <div className="relative flex-1">
          <MapPin size={16} className="absolute left-3 top-3 text-zinc-500" />
          <Input placeholder="Location / city" value={city} onChange={(e) => setCity(e.target.value)}
            data-testid="search-location-input" className="bg-zinc-950 pl-9" />
        </div>
        <Button type="submit" className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="search-submit-btn">Search</Button>
        <Button type="button" variant="outline" disabled={locating} onClick={useMyLocation}
          className="border-zinc-700" data-testid="use-my-location-btn">
          <LocateFixed size={14} className="mr-1" /> {locating ? "Locating..." : "Near me"}
        </Button>
      </form>

      {coords && (
        <div className="card-surface flex flex-wrap items-center gap-3 p-3 text-sm" data-testid="location-active-bar">
          <span className="flex items-center gap-1.5 text-[#ccff00]">
            <LocateFixed size={14} /> Sorted by distance from your location
          </span>
          <select value={radius} onChange={(e) => { const r = Number(e.target.value); setRadius(r); load({ radius: r }); }}
            data-testid="radius-select" className="rounded-md border border-zinc-800 bg-zinc-950 px-2 py-1 text-xs">
            {[5, 10, 25, 50, 100].map((r) => <option key={r} value={r}>{`Within ${r} km`}</option>)}
          </select>
          <button onClick={clearLocation} className="text-xs text-zinc-400 underline" data-testid="clear-location-btn">
            Clear location
          </button>
        </div>
      )}

      <div className="flex gap-2">
        {[{ v: "nearby", l: coords ? "Nearest First" : "Nearby Gyms" }, { v: "popular", l: "Popular Gyms" }].map((t) => (
          <button key={t.v} onClick={() => setTab(t.v)} data-testid={`tab-${t.v}`}
            className={`rounded-md border px-4 py-2 text-sm font-semibold ${
              tab === t.v ? "border-[#ccff00] bg-[#ccff00]/10 text-[#ccff00]" : "border-zinc-800 text-zinc-400"
            }`}>{t.l}</button>
        ))}
      </div>

      {gyms === null ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => <Skeleton key={i} className="h-80" />)}
        </div>
      ) : gyms.length === 0 ? (
        <Empty icon={Search} title="No gyms found" subtitle="Try a different name or city." testId="gyms-empty" />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3" data-testid="gym-list">
          {gyms.map((g) => <GymCard key={g.gym_id} gym={g} />)}
        </div>
      )}

      {recent.length > 0 && (
        <div>
          <p className="overline mb-3">Recently viewed</p>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3" data-testid="recently-viewed">
            {recent.map((g) => <GymCard key={g.gym_id} gym={g} />)}
          </div>
        </div>
      )}
        </>
      )}
    </div>
  );
}
