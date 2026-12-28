"use client";
import { BookOpen, Box, ClipboardCheck, FileText, House, type LucideIcon, Users, Wrench } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { Ask } from "@/components/Ask";
import { Mark } from "@/components/Mark";
import { Profile } from "@/components/Profile";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import type { Page } from "@/lib/usePage";
import { cn } from "@/lib/utils";

const PAGES: { href: string; also?: string; label: string; icon: LucideIcon; admin?: boolean }[] = [      // each new page adds its line. `also`: pages below it
  { href: "/", label: "Home", icon: House },
  { href: "/assets", also: "/asset", label: "Assets", icon: Box },
  { href: "/checks", label: "Checks", icon: ClipboardCheck },
  { href: "/repairs", label: "Repairs", icon: Wrench },
  { href: "/reports", label: "Reports", icon: FileText, admin: true },
  { href: "/people", label: "People", icon: Users, admin: true },
  { href: "/guidance", label: "Guidance", icon: BookOpen },
];

/** The menu, the open question and any news, around a page. Until the page is here: one moment. */
export function Shell({ on, title, children }: { on: Page; title: string; children: () => ReactNode }) {
  const path = usePathname().replace(/\/$/, "") || "/";
  const { me, page, told, error, act, busy } = on;
  const brand = me?.brand;
  useEffect(() => {                         // on the whole page, so that menus and dialogs wear it too
    if (!brand) return;
    const root = document.documentElement.style;
    root.setProperty("--primary", brand.colour);        // the brand is the accent; the menu stays light
    return () => { root.removeProperty("--primary"); };
  }, [brand?.colour]);
  if (!me || !page) {
    return (
      <div role="status" className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center text-muted-foreground">
        {error || <><Spinner />One moment…</>}
        {error && <><Button onClick={on.again}>Try again</Button><Link href="/" className="underline">Home</Link></>}
      </div>
    );
  }
  const leave = async () => {
    await api.signOut().catch(() => undefined);
    location.replace(me.simulation ? "/simulation" : "/admin/signin/");
  };
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <title>{`${title} · Asset Saathi`}</title>
      <nav aria-label="Main" className="flex shrink-0 items-center justify-between gap-4 bg-sidebar px-4 py-3 text-sm text-sidebar-foreground max-md:border-b md:border-r md:sticky md:top-0 md:h-screen md:w-56 md:flex-col md:items-stretch md:justify-start md:gap-6 md:px-3 md:py-6">
        <div className="flex min-w-0 items-center gap-3 md:px-2">
          {me.brand ? <img src={`/api/pictures/${me.brand.logo}`} alt="" className="size-10 shrink-0 rounded-lg" /> : <Mark className="size-10" />}
          <div className="min-w-0"><div className="truncate font-heading text-lg leading-tight font-bold text-foreground">{me.place}</div><div className="flex items-center gap-1.5">with Asset Saathi</div></div>
        </div>
        <div className="fixed inset-x-0 bottom-0 z-20 flex border-t bg-sidebar p-1.5 md:border-t-0 md:static md:flex-col md:gap-1 md:p-0">
          {PAGES.filter((p) => !p.admin || me.rank !== "staff").map((p) => {
            const here = path === p.href || path === p.also;
            return (
              <Link key={p.href} href={p.href} aria-current={here ? "page" : undefined}
                className={cn("flex min-h-12 flex-1 flex-col items-center justify-center gap-1 rounded-lg px-1 text-xs font-semibold text-sidebar-foreground transition-colors hover:bg-muted hover:text-foreground md:flex-none md:flex-row md:justify-start md:gap-3 md:px-3 md:text-[15px]", here && "bg-primary/10 text-primary hover:bg-primary/10 hover:text-primary")}>
                <p.icon className="size-5" aria-hidden />{p.label}
              </Link>
            );
          })}
        </div>
        <div className="md:mt-auto"><Profile me={me} onLeave={leave} /></div>
      </nav>
      <main className="mx-auto flex w-full max-w-6xl min-w-0 flex-1 flex-col gap-6 px-4 pt-4 pb-24 md:px-8 md:py-8">
        {me.simulation && <p className="rounded-lg border bg-card px-3 py-2 text-xs text-muted-foreground">Simulation: everything here is made up. Nothing reaches a real phone. <a href="/admin/signin/" className="underline">Sign in to your real place</a></p>}
        <div aria-live="polite" className="flex flex-col gap-2 empty:-mt-6">
          {told.map((line, i) => <Alert key={i} variant="success">{line}</Alert>)}
          {error && <Alert variant="danger">{error}</Alert>}
        </div>
        {page.question && <Ask question={page.question} busy={busy} onAnswer={(say, text) => act(() => api.answer(page.question!, say, text))} />}
        {children()}
      </main>
    </div>
  );
}
