"use client";
import { Download, Eye } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Nothing, PageHead, Row, Rows, Section, Tone } from "@/components/page";
import { Shell } from "@/components/Shell";
import { Upload } from "@/components/Upload";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { api, type Look, type Report, rupees } from "@/lib/api";
import { type Page, usePage } from "@/lib/usePage";

const STATE = { making: ["warn", "Being made"], ready: ["good", "Ready to review"], failed: ["bad", "Not made"] } as const;
const LINK = "inline-flex min-h-11 items-center gap-2 rounded-lg border bg-card px-3 text-sm font-medium hover:bg-muted md:min-h-9";

export default function ReportsPage() {
  const on = usePage(api.reports);
  const making = !!on.page?.reports.some((r) => r.state === "making");
  const { again } = on;
  useEffect(() => {                         // sooner than usual while one is on its way
    if (!making) return;
    const timer = setInterval(() => { if (!document.hidden) again(); }, 5000);
    return () => clearInterval(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [making]);
  return (
    <Shell on={on} title="Reports">{() => {
      const page = on.page!;
      return <>
        <PageHead title="Weekly reports" sub="The last seven days on one or two pages: what broke, what was fixed, what it cost and what needs you."
          action={<Button disabled={on.busy || making || !page.on} onClick={() => on.act(api.makeReport)}>{making ? "Being made" : "Make weekly report"}</Button>} />
        {!page.on && <Rows><Nothing title="Reports are not set up here yet" text="They need a Sarvam managed agent. The set-up guide says how." /></Rows>}
        <Section title="All reports" sub="Every admin of this place sees them. Staff do not, because they show costs.">
          <Rows>{page.reports.map((r) => <Line key={r.id} r={r} />)}{!page.reports.length && <Nothing text="No report has been made yet." />}</Rows>
        </Section>
        <Kit key={JSON.stringify(page.look)} look={page.look} on={on} />
      </>;
    }}</Shell>
  );
}

function Line({ r }: { r: Report }) {
  const [tone, says] = STATE[r.state], t = r.totals;
  return (
    <Row>
      <div className="min-w-0 flex-1 basis-72">
        <b>{r.week}</b>
        <p className="text-sm text-muted-foreground">{t.reported} reported, {t.fixed} fixed, {t.still_open} open, {rupees(t.spent)} spent</p>
        <p className="text-sm text-muted-foreground">{r.by ? `Asked for by ${r.by}` : "Started by itself"}, {r.asked}</p>
        {r.state === "making" && <p className="mt-1 text-sm">{r.again ? "The first try did not pass our checks, so it is being made again." : "This takes a minute or two. You can go on working."}</p>}
        {r.state === "failed" && <p className="mt-1 text-sm">It did not pass our checks, so it is not shown. Please ask for it again.</p>}
      </div>
      <Tone tone={tone}>{says}</Tone>
      {r.state === "making" && <Spinner />}
      {r.state === "ready" && <div className="flex gap-2">
        <a href={`/api/reports/${r.id}/pdf`} target="_blank" rel="noopener" aria-label={`View the report ${r.week}`} className={LINK}><Eye className="size-4" aria-hidden />View</a>
        <a href={`/api/reports/${r.id}/pdf?download=true`} download aria-label={`Download the report ${r.week}`} className={LINK}><Download className="size-4" aria-hidden />Download</a>
      </div>}
    </Row>
  );
}

/** The brand kit: how this place looks on its reports. */
function Kit({ look, on }: { look: Look; on: Page }) {
  const [name, setName] = useState(look.name), [line, setLine] = useState(look.line), [colour, setColour] = useState(look.colour), [weekly, setWeekly] = useState(look.weekly);
  const changed = name.trim() !== look.name || line.trim() !== look.line || colour !== look.colour || weekly !== look.weekly;
  const save = (e: FormEvent) => { e.preventDefault(); on.act(() => api.saveLook({ name: name.trim(), line: line.trim(), colour, weekly })); };
  return (
    <Section title="Brand kit" sub="Every new report wears it. Reports that are made already stay as they are.">
      <div className="grid gap-4 lg:grid-cols-2">
        <form onSubmit={save} className="flex flex-col gap-4 rounded-xl border bg-card p-5">
          <div><label htmlFor="name" className="mb-2 block text-sm font-medium">Company name</label><Input id="name" required minLength={2} maxLength={60} value={name} onChange={(e) => setName(e.target.value)} /></div>
          <div><label htmlFor="line" className="mb-2 block text-sm font-medium">Line at the bottom (optional)</label><Input id="line" maxLength={100} value={line} placeholder="Address, website or slogan" onChange={(e) => setLine(e.target.value)} /></div>
          <div className="flex items-center gap-3"><input id="colour" type="color" value={colour} className="h-11 w-16 cursor-pointer rounded-lg border bg-card p-1" onChange={(e) => setColour(e.target.value)} />
            <label htmlFor="colour" className="text-sm font-medium">Brand colour <span className="font-normal text-muted-foreground">{colour}</span></label></div>
          <label className="flex min-h-11 items-center gap-3 text-sm font-medium"><input type="checkbox" className="size-5 accent-primary" checked={weekly} onChange={(e) => setWeekly(e.target.checked)} />
            Make one by itself every Monday morning{on.me!.simulation && " (not in the simulation)"}</label>
          <Button type="submit" className="self-start" disabled={on.busy || !changed || name.trim().length < 2}>Save</Button>
        </form>
        <div className="flex flex-col gap-4">
          <div className="rounded-xl border bg-white p-5 text-stone-900">
            <p className="mb-3 text-xs text-stone-600">How the head of a report looks</p>
            <div className="flex items-center gap-3 border-b-4 pb-3" style={{ borderColor: colour }}>
              {look.logo && <img src={look.logo} alt="The logo on reports" className="max-h-12 max-w-32 object-contain" />}
              <b className="min-w-0 flex-1 break-words">{name}</b>
              <div className="text-right text-sm"><b className="block" style={{ color: colour }}>Weekly report</b>1 to 7 June</div>
            </div>
            {line && <p className="mt-4 text-xs text-stone-600">{line}</p>}
          </div>
          <Upload label="Your logo" hint="PNG or JPEG. A PNG with a clear background looks best." accept="image/png,image/jpeg,image/webp" busy={on.busy} working="Saving the logo" onFile={(file) => on.act(() => api.saveLogo(file))} />
          {look.own_logo && <Button variant="outline" className="self-start" disabled={on.busy} onClick={() => on.act(api.removeLogo)}>Remove this logo</Button>}
        </div>
      </div>
    </Section>
  );
}
