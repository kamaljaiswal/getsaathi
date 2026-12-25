"use client";
import { useCallback, useEffect, useState } from "react";
import { Ask } from "@/components/Ask";
import { Shell } from "@/components/Shell";
import { api, type Home, type Me, type Need, Problem, type Told } from "@/lib/api";
import { keepAside, setAside } from "@/lib/later";

const greeting = (hour: number) => (hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening");
const key = (n: Need) => `${n.id}:${n.kind}`;                 // it comes back when something about it changes
const TONE: Record<string, string> = { fixed: "good", closed: "good", refused: "bad", open: "warn" };

export default function HomePage() {
  const [me, setMe] = useState<Me | null>(null);
  const [home, setHome] = useState<Home | null>(null);
  const [told, setTold] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [aside, setLater] = useState<string[]>([]);

  const failed = useCallback((e: unknown) => {
    if (e instanceof Problem && e.status === 401) location.replace("/admin/signin/");
    else setError((e as Error).message);
  }, []);
  const load = useCallback(async () => {
    try {
      const [who, now] = await Promise.all([api.me(), api.home()]);
      setMe(who); setHome(now);
    } catch (e) { failed(e); }
  }, [failed]);

  useEffect(() => {
    setLater(setAside());
    load();
    const look = () => { if (!document.hidden) load(); };     // the chat may have changed things meanwhile
    const timer = setInterval(look, 20000);
    document.addEventListener("visibilitychange", look);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", look); };
  }, [load]);

  async function act(work: () => Promise<Told>) {
    if (busy) return;
    setBusy(true); setError(""); setTold([]);
    try { setTold((await work()).told); } catch (e) { failed(e); }
    await load();
    setBusy(false);
  }

  if (!me || !home) return <div className="wait" role="status">{error || "One moment…"}{error && <button onClick={() => { setError(""); load(); }}>Try again</button>}</div>;
  const needs = (home.needs ?? []).filter((n) => !aside.includes(key(n)) && n.id !== home.question?.about);
  const put = (home.needs ?? []).filter((n) => aside.includes(key(n)));
  const wait = busy || !!home.question;                       // one question at a time
  const count = needs.length + (home.question ? 1 : 0);

  return (
    <Shell me={me}>
      <header>
        <h1>{greeting(home.hour)}, {me.name}</h1>
        <p className="soft">{home.day}. {count === 0 ? "You are up to date." : count === 1 ? "One thing needs you." : `${count} things need you.`}</p>
      </header>
      <div aria-live="polite">
        {told.map((line, i) => <div key={i} className="box good">{line}</div>)}
        {error && <div className="box bad">{error}</div>}
      </div>
      {home.question && <Ask question={home.question} busy={busy} onAnswer={(say, text) => act(() => api.answer(home.question!, say, text))} />}

      {home.sent ? (
        <section>
          <h2>What you sent</h2>
          <div className="card">
            {home.sent.map((s) => (
              <div key={s.id} className="line"><b>{s.title}</b><span className={`tag ${TONE[s.status] ?? "grey"}`}>{s.text}</span></div>
            ))}
            {!home.sent.length && <div className="empty"><b>Nothing yet</b><p className="soft">Write to Saathi on WhatsApp when something is broken.</p></div>}
          </div>
        </section>
      ) : (
        <div className="columns">
          <section className="wide">
            <h2>Needs you</h2>
            <div className="card">
              {needs.map((n) => (
                <div key={key(n)} className="line">
                  <div className="what">
                    <div className="row"><span className={`tag ${n.tone}`}>{n.kind}</span><b>{n.title}</b></div>
                    <p className="soft">{n.text}</p>
                  </div>
                  <div className="row">
                    {n.remind && <button className="main" disabled={wait} onClick={() => act(() => api.begin("remind", n.id))}>{n.remind}</button>}
                    <button className={n.remind ? "" : "main"} disabled={wait} aria-label={`It works, close it: ${n.title}`} onClick={() => act(() => api.begin("close", n.id))}>It works, close it</button>
                    <button className="link" aria-label={`Later: ${n.title}`} onClick={() => setLater(keepAside([...aside, key(n)]))}>Later</button>
                  </div>
                </div>
              ))}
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
    </Shell>
  );
}
