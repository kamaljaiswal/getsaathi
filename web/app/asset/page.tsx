"use client";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback } from "react";
import { Cost } from "@/components/Cost";
import { Details } from "@/components/Details";
import { Documents, Glance } from "@/components/Profile360";
import { Nothing, PageHead, Row, Rows, Section, Tone } from "@/components/page";
import { RepairCard } from "@/components/RepairCard";
import { ServicePlan } from "@/components/ServicePlan";
import { Shell } from "@/components/Shell";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { api, gone, type Paper, rupees } from "@/lib/api";
import { usePage } from "@/lib/usePage";
import { cn } from "@/lib/utils";

const DOT: Record<string, string> = { good: "bg-success-foreground", warn: "bg-warning-foreground", bad: "bg-danger-foreground", grey: "bg-muted-foreground/50" };

export default function AssetPage() {
  return <Suspense><One /></Suspense>;                       // the id is only known in the browser
}

function One() {
  const id = useSearchParams().get("id") ?? "0";
  const on = usePage(useCallback(() => api.asset(id), [id]));
  return (
    <Shell on={on} title={on.page?.name ?? "Asset"}>{() => {
      const a = on.page!;
      return <>
        <PageHead title={<span className="flex flex-wrap items-center gap-3">{a.name}<Tone tone={a.state === "Working" ? "good" : a.tone}>{a.state}</Tone></span>} sub={`${a.tag}${a.place && `, ${a.place}`}`}>
          <Link href="/assets" className="inline-flex min-h-11 items-center gap-2 font-semibold text-primary md:min-h-8"><ArrowLeft className="size-4" aria-hidden />Back to Assets</Link>
        </PageHead>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-stretch">
          {a.photo && <img className="aspect-4/3 w-full rounded-xl object-cover sm:w-64" src={`/api/pictures/${a.photo}`} alt={a.name} />}
          <Alert variant={a.call && !a.retired ? "success" : "default"} className="flex-1 content-center p-5">
            <AlertTitle className="text-lg">{a.retired ? gone(a.retired) : a.call ? `Call first: ${a.call}` : "Nobody on record to call"}</AlertTitle>
            <AlertDescription className="text-[15px] text-inherit">{a.retired ? "It is off the list. Its papers, repairs and costs are kept here." : a.why}</AlertDescription>
          </Alert>
        </div>
        {a.glance && <Glance facts={a.glance} />}
        {!a.retired && (a.open.length > 0 || a.state !== "Working") && <Section title="Waiting for a repair">
          <Rows>
            {a.open.map((x) => <RepairCard key={x.id} x={x} on={on} here />)}
            {!a.open.length && <Nothing text="Somebody else has reported it already." />}
          </Rows>
        </Section>}
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <div className="flex min-w-0 flex-col gap-6">
          <Section title="What is covered" action={!a.retired && <Button variant="outline" disabled={on.waiting} onClick={() => on.act(() => api.cover(a.id))}>Add warranty or AMC</Button>}>
            {a.papers.map((p, i) => <PaperCard key={i} p={p} />)}
            {!a.papers.length && <Rows><Nothing text="No warranty or AMC is on record." /></Rows>}
          </Section>
          {!a.retired && <ServicePlan key={`service-${a.id}`} asset={a} on={on} />}
          <Details key={a.id} asset={a} on={on} />
          <Documents files={a.documents} missing={a.missing} />
          </div>
          <Section title="History" sub={a.people ? undefined : "Of the repairs, only those you reported."}>
            <Rows>
              {a.life.map((e, i) => <Row key={i} small>
                <div className="flex min-w-0 flex-1 basis-52 items-start gap-3"><span aria-hidden className={cn("mt-1.5 size-2.5 shrink-0 rounded-full", DOT[e.tone] ?? DOT.grey)} />
                  <span className="min-w-0 break-words"><span className="block text-xs text-muted-foreground">{e.on}</span>{e.what}</span></div>
                {e.amount != null && <b className="tabular-nums">{rupees(e.amount)}</b>}
              </Row>)}
              {!a.life.length && <Nothing text="Nothing has been recorded yet." />}
            </Rows>
          </Section>
        </div>
        {a.money && <Cost asset={a.id} money={a.money} on={on} />}
        {a.people && <Section title={a.retired ? "Bring it back" : "Retire"}>
          <Rows><Row><span className="text-muted-foreground">{a.retired ? "Retired by mistake, or found again? Put it back on the list." : "Sold, scrapped, given away or lost? It leaves the list, and its history is kept."}</span>
            {a.retired ? <Button variant="outline" disabled={on.busy} onClick={() => on.act(() => api.bringBack(a.id))}>Bring it back</Button>
              : <Button variant="outline" disabled={on.waiting} onClick={() => on.act(() => api.retire(a.id))}>Retire this asset</Button>}
          </Row></Rows>
        </Section>}
      </>;
    }}</Shell>
  );
}

function PaperCard({ p }: { p: Paper }) {
  return (
    <Rows>
      <Row><b>{p.title}</b><Tone tone={p.soon ? "warn" : p.stands === "In force" ? "good" : "grey"}>{p.soon ? "Ends soon" : p.stands}</Tone></Row>
      <Row small><span>{p.from ? "Dates" : "Until"}</span><span>{p.from ? `${p.from} to ${p.to}` : p.to}</span></Row>
      {p.lines.map((l) => <Row key={l.k} small><span>{l.k}</span><span>{l.v}</span></Row>)}
      {p.file && <Row small><a className="font-semibold text-primary hover:underline" href={`/api/files/${p.file}`} target="_blank" rel="noreferrer">See the photo of the paper</a></Row>}
    </Rows>
  );
}
