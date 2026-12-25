"use client";
import { BookOpen, Box, House, type LucideIcon, Wrench } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Ask } from "@/components/Ask";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import type { Page } from "@/lib/usePage";
import { cn } from "@/lib/utils";

const RANK = { owner: "Owner", admin: "Admin", staff: "Staff" };
const PAGES: { href: string; also?: string; label: string; icon: LucideIcon }[] = [      // each new page adds its line. `also`: pages below it
  { href: "/", label: "Home", icon: House },
  { href: "/assets", also: "/asset", label: "Assets", icon: Box },
  { href: "/guidance", label: "Guidance", icon: BookOpen },
  { href: "/repairs", label: "Repairs", icon: Wrench },
];

/** The menu, the open question and any news, around a page. Until the page is here: one moment. */
export function Shell({ on, title, children }: { on: Page; title: string; children: () => ReactNode }) {
  const path = usePathname().replace(/\/$/, "") || "/";
  const { me, page, told, error, act, busy } = on;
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
      <title>{`${title} · Saathi`}</title>
      <nav aria-label="Main" className="flex shrink-0 items-center justify-between gap-4 bg-sidebar px-4 py-3 text-sm text-sidebar-foreground md:sticky md:top-0 md:h-screen md:w-56 md:flex-col md:items-stretch md:justify-start md:gap-6 md:px-3 md:py-6">
        <div className="min-w-0 md:px-3"><div className="font-heading text-2xl font-bold text-white">Saathi</div><div className="truncate">{me.place}</div></div>
        <div className="fixed inset-x-0 bottom-0 z-20 flex bg-sidebar p-1.5 md:static md:flex-col md:gap-1 md:p-0">
          {PAGES.map((p) => {
            const here = path === p.href || path === p.also;
            return (
              <Link key={p.href} href={p.href} aria-current={here ? "page" : undefined}
                className={cn("flex min-h-12 flex-1 flex-col items-center justify-center gap-1 rounded-lg px-1 text-xs font-semibold text-white transition-colors hover:bg-white/10 md:flex-none md:flex-row md:justify-start md:gap-3 md:px-3 md:text-[15px]", here && "bg-primary hover:bg-primary")}>
                <p.icon className="size-5" aria-hidden />{p.label}
              </Link>
            );
          })}
        </div>
        <div className="flex items-center gap-3 md:mt-auto md:flex-col md:items-start md:gap-1 md:px-3">
          <div className="hidden md:block"><div className="font-semibold text-white">{me.name}</div><div>{RANK[me.rank]}</div></div>
          <button className="min-h-11 whitespace-nowrap text-white underline-offset-4 hover:underline md:min-h-8" onClick={leave}>{me.simulation ? "Back to the chats" : "Sign out"}</button>
        </div>
      </nav>
      <main className="mx-auto flex w-full max-w-6xl min-w-0 flex-1 flex-col gap-6 px-4 pt-4 pb-24 md:px-8 md:py-8">
        {me.simulation && <Alert variant="warning">Simulation: this place, its people and its vendors are made up. Nothing here reaches a real phone.</Alert>}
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
