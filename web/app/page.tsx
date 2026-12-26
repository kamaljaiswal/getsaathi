"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Nothing, PageHead, Row, Rows, Section, Tone } from "@/components/page";
import { Shell } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { api, type Home, type Need, rupees } from "@/lib/api";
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
        <PageHead title={`${greeting(home.hour)}, ${on.me!.name}`} sub={`${home.day}. ${count === 0 ? "You are up to date." : count === 1 ? "One thing needs you." : `${count} things need you.`}`} />
        {home.counts && <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Figure href="/assets" label="Assets" n={home.counts.assets} />
          <Figure href="/repairs" label="Open repairs" n={home.counts.open} />
          <Figure href="/assets?show=2" label="Cover ends in 30 days" n={home.counts.ending} />
          <Figure href="/assets?show=3" label="Without cover" n={home.counts.uncovered} />
        </div>}
        {home.sent ? <SentList sent={home.sent} /> : (
          <div className="grid items-start gap-6 lg:grid-cols-[2fr_1fr]">
            <div className="flex min-w-0 flex-col gap-6">
              <Section title={needs.length ? `Needs you (${needs.length})` : "Needs you"}>
                <Rows>
                  {needs.map((n) => <NeedLine key={key(n)} n={n} on={on} onLater={() => setLater(keepAside([...aside, key(n)]))} />)}
                  {!needs.length && <Nothing title="Nothing needs you now" text="Repairs that get stuck show up here." />}
                </Rows>
                {put.length > 0 && <p className="text-muted-foreground">Set aside until tomorrow: {put.map((n) => n.title).join(", ")}. <Button variant="link" onClick={() => setLater(keepAside([]))}>Bring back</Button></p>}
              </Section>
              {!!home.changed?.length && <Section title="Changed today">
                <Rows>{home.changed.map((c, i) => <Row key={i} small><span>{c.text}</span><span className="text-muted-foreground">{c.at}</span></Row>)}</Rows>
              </Section>}
            </div>
            <Section title="Coming up">
              <Rows>
                {home.coming?.map((c, i) => <Link key={i} href={`/asset?id=${c.asset}`} className="flex flex-col gap-0.5 px-5 py-4 hover:bg-muted/50"><span className="text-xs font-semibold text-primary">{c.when}</span><b>{c.title}</b><span className="text-sm text-muted-foreground">{c.text}</span></Link>)}
                {!home.coming?.length && <Nothing text="Nothing in the next 90 days." />}
              </Rows>
            </Section>
          </div>
        )}
        {home.figures && <Section title="Statistics">
          <div className="grid items-start gap-3 lg:grid-cols-[1fr_2fr]">
            <div className="grid grid-cols-2 gap-3">
              <Figure href="/assets" label="Paid in all, so far" n={rupees(home.figures.total)} small />
              <Figure href="/repairs" label={`Paid for repairs in ${home.figures.year}`} n={rupees(home.figures.spent)} small />
              <Figure href="/repairs" label={`Repairs closed in ${home.figures.year}`} n={home.figures.closed} small />
              <Figure href="/repairs" label="Reported this month" n={home.figures.month} small />
            </div>
            <Rows>
              <Row small><b>Reported most in {home.figures.year}</b><span className="text-muted-foreground">How often, and what was paid</span></Row>
              {home.figures.most.map((x) => <Row key={x.id} small><Link href={`/asset?id=${x.id}`} className="font-semibold hover:text-primary hover:underline">{x.name}</Link><span className="tabular-nums">{x.n === 1 ? "once" : `${x.n} times`}, {rupees(x.paid)}</span></Row>)}
              {!home.figures.most.length && <Nothing text="No repair has been reported this year." />}
            </Rows>
          </div>
        </Section>}
      </>;
    }}</Shell>
  );
}

function Figure({ href, label, n, small }: { href: string; label: string; n: number | string; small?: boolean }) {
  return (
    <Link href={href} className="rounded-xl bg-card px-4 py-3 shadow-xs ring-1 ring-foreground/10 transition-colors hover:bg-muted/50">
      <span className="block text-xs font-medium text-muted-foreground">{label}</span>
      <span className={`block font-semibold tabular-nums ${small ? "text-lg" : "text-2xl"}`}>{n}</span>
    </Link>
  );
}

function NeedLine({ n, on, onLater }: { n: Need; on: Page; onLater: () => void }) {
  return (
    <Row>
      <div className="flex min-w-0 flex-1 basis-80 flex-col gap-1.5 break-words">
        <div className="flex flex-wrap items-center gap-2"><Tone tone={n.tone}>{n.kind}</Tone><b>{n.title}</b></div>
        <p className="text-sm text-muted-foreground">{n.text}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        {n.remind && <Button disabled={on.waiting} onClick={() => on.act(() => api.begin("remind", n.id))}>{n.remind}</Button>}
        {n.ask && <Button disabled={on.waiting} aria-label={`Ask a vendor: ${n.title}`} onClick={() => on.act(() => api.begin("ask", n.id))}>Ask a vendor</Button>}
        <Button variant={n.remind || n.ask ? "outline" : "default"} disabled={on.waiting} aria-label={`It works, close it: ${n.title}`} onClick={() => on.act(() => api.begin("close", n.id))}>It works, close it</Button>
        <Button variant="ghost" aria-label={`Later: ${n.title}`} onClick={onLater}>Later</Button>
      </div>
    </Row>
  );
}

function SentList({ sent }: { sent: NonNullable<Home["sent"]> }) {
  return (
    <Section title="What you sent">
      <Rows>
        {sent.map((s) => <Row key={s.id}><b>{s.title}</b><Tone tone={TONE[s.status] ?? "grey"}>{s.text}</Tone></Row>)}
        {!sent.length && <Nothing title="Nothing yet" text="Write to Saathi on WhatsApp when something is broken." />}
      </Rows>
    </Section>
  );
}
