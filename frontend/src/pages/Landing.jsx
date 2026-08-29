import { Link } from "react-router-dom";
import { ArrowRight, ShieldCheck, Wallet, Users2 } from "lucide-react";
import { Logo } from "@/components/Common";
import { Button } from "@/components/ui/button";

const HERO = "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?w=1600&q=80";

export default function Landing() {
  return (
    <div className="min-h-screen bg-[#09090b]">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5">
        <Logo />
        <div className="flex gap-2">
          <Link to="/login"><Button variant="ghost" data-testid="landing-login-btn">Login</Button></Link>
          <Link to="/register">
            <Button className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="get-started-btn">Get Started</Button>
          </Link>
        </div>
      </header>

      <section className="relative overflow-hidden border-y border-zinc-800">
        <img src={HERO} alt="Gym" className="absolute inset-0 h-full w-full object-cover opacity-25" />
        <div className="relative mx-auto max-w-6xl px-4 py-24 md:py-32">
          <p className="overline">Gym management, simplified</p>
          <h1 className="mt-4 max-w-3xl font-display text-4xl leading-[0.95] sm:text-5xl lg:text-6xl">
            Run your gym. Track your <span className="text-[#ccff00]">membership.</span> Nothing slips.
          </h1>
          <p className="mt-5 max-w-xl text-base text-zinc-400">
            GYM MONITOR connects members and gym owners — discovery, membership requests, fee tracking,
            expiry reminders and a community feed for gym issues.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/register">
              <Button size="lg" className="bg-[#ccff00] text-black hover:bg-[#b3e600]" data-testid="landing-join-btn">
                Find a gym <ArrowRight size={16} className="ml-1" />
              </Button>
            </Link>
            <Link to="/register?role=admin">
              <Button size="lg" variant="outline" className="border-zinc-700" data-testid="landing-owner-btn">
                I own a gym
              </Button>
            </Link>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-4 py-16 md:grid-cols-3">
        {[
          { icon: Users2, t: "Members & requests", d: "Approve joins, assign plans, set start & expiry dates in one click." },
          { icon: Wallet, t: "Fees without chasing", d: "Record cash, UPI or card payments and auto-track dues and overdues." },
          { icon: ShieldCheck, t: "Gym community", d: "Members report broken equipment; owners resolve and everyone sees it." },
        ].map((f) => (
          <div key={f.t} className="card-surface p-6">
            <f.icon className="text-[#ccff00]" />
            <p className="mt-4 font-display text-2xl">{f.t}</p>
            <p className="mt-2 text-sm text-zinc-400">{f.d}</p>
          </div>
        ))}
      </section>
    </div>
  );
}
