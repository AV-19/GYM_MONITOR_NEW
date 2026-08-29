import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { MapPin, Phone, Clock, ExternalLink, Mail } from "lucide-react";
import { api, inr, fileUrl } from "@/lib/api";
import { Skeleton } from "@/components/Common";
import { Button } from "@/components/ui/button";

export default function GymDetail() {
  const { gymId } = useParams();
  const [gym, setGym] = useState(null);

  useEffect(() => { api.get(`/gyms/${gymId}`).then(({ data }) => setGym(data)); }, [gymId]);

  if (!gym) return <div className="space-y-4"><Skeleton className="h-56" /><Skeleton className="h-40" /></div>;

  const maps = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(gym.address || gym.name)}`;

  return (
    <div className="space-y-6" data-testid="gym-detail-page">
      <div className="relative h-56 overflow-hidden rounded-md sm:h-72">
        <img src={fileUrl(gym.cover_image)} alt={gym.name} className="h-full w-full object-cover" />
        <div className="absolute inset-0 bg-gradient-to-t from-zinc-950 to-transparent" />
        <div className="absolute bottom-4 left-4 flex items-center gap-3">
          {gym.logo && <img src={fileUrl(gym.logo)} alt="logo" className="h-14 w-14 rounded-md border border-zinc-700 object-cover" />}
          <div>
            <h1 className="font-display text-4xl leading-none" data-testid="gym-detail-name">{gym.name}</h1>
            <p className="mt-1 flex items-center gap-1 text-xs text-zinc-300"><MapPin size={12} /> {gym.address}</p>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <Link to={`/gyms/${gym.gym_id}/join`}>
          <Button className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="detail-join-btn">Join / Register</Button>
        </Link>
        <a href={`tel:${gym.phone}`}><Button variant="outline" className="border-zinc-700" data-testid="contact-gym-btn"><Phone size={14} className="mr-1" /> Contact Gym</Button></a>
        <a href={maps} target="_blank" rel="noreferrer"><Button variant="outline" className="border-zinc-700" data-testid="gym-map-btn"><ExternalLink size={14} className="mr-1" /> Open in Maps</Button></a>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <div className="card-surface p-5">
            <p className="overline">About</p>
            <p className="mt-2 text-sm text-zinc-300">{gym.description}</p>
            <div className="mt-4 grid gap-2 text-sm text-zinc-400 sm:grid-cols-2">
              <p className="flex items-center gap-2"><Clock size={14} /> {gym.opening_hours}</p>
              <p className="flex items-center gap-2"><Phone size={14} /> {gym.phone}</p>
              <p className="flex items-center gap-2"><Mail size={14} /> {gym.email}</p>
              <p className="flex items-center gap-2"><MapPin size={14} /> {gym.city}</p>
            </div>
          </div>

          {gym.photos?.length > 0 && (
            <div className="card-surface p-5">
              <p className="overline">Gym photos</p>
              <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
                {gym.photos.map((p, i) => (
                  <img key={i} src={fileUrl(p)} alt={`gym ${i}`} className="h-28 w-full rounded-md object-cover" />
                ))}
              </div>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="card-surface p-5">
              <p className="overline">Facilities</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {(gym.facilities || []).map((f) => <span key={f} className="rounded bg-zinc-800 px-2 py-1 text-xs">{f}</span>)}
              </div>
            </div>
            <div className="card-surface p-5">
              <p className="overline">Equipment</p>
              <ul className="mt-3 space-y-1 text-sm text-zinc-300">
                {(gym.equipment || []).map((e) => <li key={e}>• {e}</li>)}
              </ul>
            </div>
          </div>

          <div className="card-surface p-5">
            <p className="overline">Weekly schedule</p>
            <ul className="mt-3 space-y-1 text-sm text-zinc-300">
              {(gym.weekly_schedule || []).map((s) => <li key={s}>{s}</li>)}
            </ul>
            {gym.rules?.length > 0 && (
              <>
                <p className="overline mt-5">Gym rules</p>
                <ul className="mt-2 space-y-1 text-sm text-zinc-400">{gym.rules.map((r) => <li key={r}>• {r}</li>)}</ul>
              </>
            )}
          </div>
        </div>

        <div className="card-surface h-fit p-5" data-testid="membership-plans">
          <p className="overline">Membership plans</p>
          <div className="mt-3 space-y-3">
            {(gym.plans || []).map((p) => (
              <div key={p.plan_id} className="rounded-md border border-zinc-800 bg-zinc-950 p-4" data-testid="plan-card">
                <div className="flex items-baseline justify-between">
                  <p className="font-display text-2xl">{p.name}</p>
                  <p className="font-display text-2xl text-[#ccff00]">{inr(p.price)}</p>
                </div>
                <p className="mt-1 text-xs text-zinc-500">{p.duration_months} month(s) · {p.description}</p>
              </div>
            ))}
          </div>
          <Link to={`/gyms/${gym.gym_id}/join`}>
            <Button className="mt-4 w-full bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="plans-join-btn">Join with a plan</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
