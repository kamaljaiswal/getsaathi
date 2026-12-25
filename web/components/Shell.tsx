"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Ask } from "@/components/Ask";
import { api } from "@/lib/api";
import type { Page } from "@/lib/usePage";

const RANK = { owner: "Owner", admin: "Admin", staff: "Staff" };
const PAGES = [                                             // each new page adds its line. `also`: pages below it
  { href: "/", label: "Home", icon: "M4 11l8-7 8 7v9h-6v-6h-4v6H4z" },
  { href: "/assets", also: "/asset", label: "Assets", icon: "M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10" },
  { href: "/guidance", label: "Guidance", icon: "M5 4h9a4 4 0 0 1 4 4v12H9a4 4 0 0 1-4-4zM9 9h5M9 13h5" },
  { href: "/repairs", label: "Repairs", icon: "M14 6a4 4 0 0 0 5 5l-8 8a2.8 2.8 0 0 1-4-4l8-8M19 11a4 4 0 0 0 1-5l-3 3-2-2 3-3a4 4 0 0 0-4 2" },
];

/** The menu, the open question and any news, around a page. Until the page is here: one moment. */
export function Shell({ on, title, children }: { on: Page; title: string; children: () => ReactNode }) {
  const path = usePathname().replace(/\/$/, "") || "/";
  const { me, page, told, error, act, busy } = on;
  if (!me || !page) {
    return <div className="wait" role="status">{error || "One moment…"}{error && <><button onClick={on.again}>Try again</button><Link href="/">Home</Link></>}</div>;
  }
  const leave = async () => {
    await api.signOut().catch(() => undefined);
    location.replace(me.simulation ? "/simulation" : "/admin/signin/");
  };
  return (
    <div className="shell">
      <title>{`${title} · Saathi`}</title>
      <nav aria-label="Main" className="side">
        <div className="place"><div className="brand">Saathi</div><div>{me.place}</div></div>
        <div className="links">
          {PAGES.map((p) => (
            <Link key={p.href} href={p.href} aria-current={path === p.href || path === p.also ? "page" : undefined}>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={p.icon} /></svg>
              {p.label}
            </Link>
          ))}
        </div>
        <div className="who">
          <div><b>{me.name}</b><span>{RANK[me.rank]}</span></div>
          <button onClick={leave}>{me.simulation ? "Back to the chats" : "Sign out"}</button>
        </div>
      </nav>
      <main>
        {me.simulation && <div className="box warn">Simulation: this place, its people and its vendors are made up. Nothing here reaches a real phone.</div>}
        <div aria-live="polite">
          {told.map((line, i) => <div key={i} className="box good">{line}</div>)}
          {error && <div className="box bad">{error}</div>}
        </div>
        {page.question && <Ask question={page.question} busy={busy} onAnswer={(say, text) => act(() => api.answer(page.question!, say, text))} />}
        {children()}
      </main>
    </div>
  );
}
