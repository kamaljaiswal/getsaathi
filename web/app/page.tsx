"use client";
import { useEffect, useState } from "react";
import { Shell } from "@/components/Shell";
import { api, type Home, type Need } from "@/lib/api";
import { keepAside, setAside } from "@/lib/later";
import { type Page, usePage } from "@/lib/usePage";

const greeting = (hour: number) => (hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening");
const key = (n: Need) => `${n.id}:${n.kind}`;                 // it comes back when something about it changes
const TONE: Record<string, string> = { fixed: "good", closed: "good", refused: "bad", open: "warn" };

export default function HomePage() {
  const on = usePage(api.home);
  const [aside, setLater] = useState<string[]>([]);
  useEffect(() => setLater(setAside()), []);
  return (
    <Shell on={on} title="Home">{() => {
      const home = on.page!, all = (home.needs ?? []).filter((n) => n.id !== home.question?.about);
      const needs = all.filter((n) => !aside.includes(key(n))), put = all.filter((n) => aside.includes(key(n)));
      const count = needs.length + (home.question ? 1 : 0);
      return <>
        <header>
          <h1>{greeting(home.hour)}, {on.me!.name}</h1>
          <p className="soft">{home.day}. {count === 0 ? "You are up to date." : count === 1 ? "One thing needs you." : `${count} things need you.`}</p>
        </header>
        {home.sent ? <SentList sent={home.sent} /> : (
          <div className="columns">
            <section className="wide">
              <h2>Needs you</h2>
              <div className="card">
                {needs.map((n) => <NeedLine key={key(n)} n={n} on={on} onLater={() => setLater(keepAside([...aside, key(n)]))} />)}
                {!needs.length && <div className="empty"><b>Nothing needs you now</b><p className="soft">Repairs that get stuck show up here.</p></div>}
              </div>
              {put.length > 0 && <p className="soft">Set aside until tomorrow: {put.map((n) => n.title).join(", ")}. <button className="link" onClick={() => setLater(keepAside([]))}>Bring back</button></p>}
              {!!home.changed?.length && <>
                <h2>Changed today</h2>
                <div className="card">{home.changed.map((c, i) => <div key={i} className="line small"><span>{c.text}</span><span className="soft">{c.at}</span></div>)}</div>
              </>}
            </section>
            <section className="narrow">
              <h2>Coming up</h2>
              <div className="card">
                {home.coming?.map((c, i) => <div key={i} className="line stack"><span className="when">{c.when}</span><b>{c.title}</b><span className="soft">{c.text}</span></div>)}
                {!home.coming?.length && <div className="empty"><p className="soft">Nothing in the next 90 days.</p></div>}
              </div>
            </section>
          </div>
        )}
      </>;
    }}</Shell>
  );
}

function NeedLine({ n, on, onLater }: { n: Need; on: Page; onLater: () => void }) {
  return (
    <div className="line">
      <div className="what">
        <div className="row"><span className={`tag ${n.tone}`}>{n.kind}</span><b>{n.title}</b></div>
        <p className="soft">{n.text}</p>
      </div>
      <div className="row">
        {n.remind && <button className="main" disabled={on.waiting} onClick={() => on.act(() => api.begin("remind", n.id))}>{n.remind}</button>}
        <button className={n.remind ? "" : "main"} disabled={on.waiting} aria-label={`It works, close it: ${n.title}`} onClick={() => on.act(() => api.begin("close", n.id))}>It works, close it</button>
        <button className="link" aria-label={`Later: ${n.title}`} onClick={onLater}>Later</button>
      </div>
    </div>
  );
}

function SentList({ sent }: { sent: NonNullable<Home["sent"]> }) {
  return (
    <section>
      <h2>What you sent</h2>
      <div className="card">
        {sent.map((s) => <div key={s.id} className="line"><b>{s.title}</b><span className={`tag ${TONE[s.status] ?? "grey"}`}>{s.text}</span></div>)}
        {!sent.length && <div className="empty"><b>Nothing yet</b><p className="soft">Write to Saathi on WhatsApp when something is broken.</p></div>}
      </div>
    </section>
  );
}
