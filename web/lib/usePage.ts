"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Me, Problem, type Question, type Told } from "@/lib/api";

/** What every page does alike: load, look again now and then, act, and leave when signed out. */
export function usePage<T extends { question: Question | null }>(get: () => Promise<T>) {
  const [me, setMe] = useState<Me | null>(null);
  const [page, setPage] = useState<T | null>(null);
  const [told, setTold] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const newest = useRef(0);

  const failed = useCallback((e: unknown) => {
    if (e instanceof Problem && e.status === 401) location.replace("/admin/signin/");
    else setError((e as Error).message);
  }, []);
  const load = useCallback(async () => {
    const mine = ++newest.current;
    try {
      const [who, now] = await Promise.all([api.me(), get()]);
      // A practice copy is shown only in the tab that opened it from the simulation: a typed address asks for sign-in.
      if (who.simulation && !sessionStorage.getItem("practice")) return location.replace("/admin/signin/");
      if (mine === newest.current) { setMe(who); setPage(now); }        // a slow, older answer must not win
    } catch (e) { if (mine === newest.current) failed(e); }
  }, [get, failed]);

  useEffect(() => {
    load();
    const look = () => { if (!document.hidden) load(); };               // the chat may have changed things meanwhile
    const timer = setInterval(look, 20000);
    document.addEventListener("visibilitychange", look);
    return () => { newest.current++; clearInterval(timer); document.removeEventListener("visibilitychange", look); };
  }, [load]);

  async function act(work: () => Promise<Told>) {
    if (busy) return;
    setBusy(true); setError(""); setTold([]);
    try { setTold((await work()).told); } catch (e) { failed(e); }
    await load();
    setBusy(false);
  }
  const again = () => { setError(""); load(); };
  return { me, page, told, error, again, act, waiting: busy || !!page?.question, busy };
}
export type Page = ReturnType<typeof usePage>;
