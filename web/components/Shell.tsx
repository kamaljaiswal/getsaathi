"use client";
import type { ReactNode } from "react";
import { api, type Me } from "@/lib/api";

const RANK = { owner: "Owner", admin: "Admin", staff: "Staff" };
const PAGES = [{ href: "/admin/", label: "Home", icon: "M4 11l8-7 8 7v9h-5v-6H9v6H4z" }];     // each new page adds its line

export function Shell({ me, children }: { me: Me; children: ReactNode }) {
  const leave = async () => {
    await api.signOut().catch(() => undefined);
    location.replace(me.simulation ? "/simulation" : "/admin/signin/");
  };
  return (
    <div className="shell">
      <nav aria-label="Main" className="side">
        <div className="place"><div className="brand">Saathi</div><div>{me.place}</div></div>
        <div className="links">
          {PAGES.map((p) => (
            <a key={p.href} href={p.href} aria-current="page">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" aria-hidden="true"><path d={p.icon} /></svg>
              {p.label}
            </a>
          ))}
        </div>
        <div className="who">
          <div><b>{me.name}</b><span>{RANK[me.rank]}</span></div>
          <button onClick={leave}>{me.simulation ? "Back to the chats" : "Sign out"}</button>
        </div>
      </nav>
      <main>
        {me.simulation && <div className="box warn">Simulation: this place, its people and its vendors are made up. Nothing here reaches a real phone.</div>}
        {children}
      </main>
    </div>
  );
}
