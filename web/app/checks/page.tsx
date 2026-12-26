"use client";
import { Download } from "lucide-react";
import { type FormEvent, useState } from "react";
import { BOX } from "@/components/Details";
import { Nothing, PageHead, Row, Rows, Section, Tone } from "@/components/page";
import { Shell } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, type Check, type CheckLine, type Checks, type Finding } from "@/lib/api";
import { type Page, usePage } from "@/lib/usePage";

const SAY: [Finding, string][] = [["here", "Here"], ["moved", "Moved"], ["missing", "Not found"], ["damaged", "Damaged"]];
const TONE = { here: "good", moved: "warn", missing: "bad", damaged: "warn" };
const ASKS = { moved: "Where is it now?", damaged: "What is wrong with it?" };
const FILTERS: [string, (x: CheckLine) => boolean][] = [
  ["All", () => true], ["Still to check", (x) => !x.found], ["Needs attention", (x) => !!x.found && x.found !== "here" && !x.settled],
];

export default function ChecksPage() {
  const on = usePage(api.checks);
  return (
    <Shell on={on} title="Checks">{() => {
      const page = on.page!, admin = on.me!.rank !== "staff";
      return <>
        <PageHead title="Asset checks" sub="See that what is on record is really there, and put right what is not." />
        {page.now ? <Running key={page.now.id} check={page.now} on={on} admin={admin} />
          : admin ? <Start page={page} on={on} /> : <Rows><Nothing title="No check is open" text="An admin starts one. You can then say here what you find." /></Rows>}
        {admin && <Section title="Finished checks"><Rows>
          {page.before.map((r) => <Row key={r.id}>
            <div className="min-w-0 flex-1 basis-72"><b>{r.scope}</b><p className="text-sm text-muted-foreground">Finished {r.ended}. Started by {r.by}.</p></div>
            <Counts check={r} /><Csv check={r} />
            <Problems check={r} on={on} />
          </Row>)}
          {!page.before.length && <Nothing text="No check has been finished yet." />}
        </Rows></Section>}
      </>;
    }}</Shell>
  );
}

function Start({ page, on }: { page: Checks; on: Page }) {
  const [what, setWhat] = useState("");
  const go = (e: FormEvent) => {
    e.preventDefault();
    const [kind, ...rest] = what.split(":"), value = rest.join(":");
    on.act(() => api.startCheck({ place: kind === "place" ? value : null, category: kind === "category" ? value : null }));
  };
  return (
    <Section title="Start a check"><Rows><Row><form onSubmit={go} className="flex w-full flex-wrap items-end gap-3">
      <div className="flex-1 basis-60"><label htmlFor="what" className="mb-2 block text-sm font-medium">What to check</label>
        <select id="what" className={BOX} value={what} onChange={(e) => setWhat(e.target.value)}>
          <option value="">Everything</option>
          {!!page.categories.length && <optgroup label="Category">{page.categories.map((x) => <option key={x} value={`category:${x}`}>{x}</option>)}</optgroup>}
          {!!page.places.length && <optgroup label="Place">{page.places.map((x) => <option key={x} value={`place:${x}`}>{x}</option>)}</optgroup>}
        </select></div>
      <Button type="submit" className="h-10" disabled={on.busy}>Start</Button>
    </form></Row></Rows></Section>
  );
}

function Running({ check, on, admin }: { check: Check; on: Page; admin: boolean }) {
  const [pick, setPick] = useState(0);
  const [sure, setSure] = useState(false);
  const left = check.counts.waiting ?? 0, done = check.total - left;
  const end = () => (left && !sure ? setSure(true) : on.act(() => api.endCheck(check.id)));
  const rows = check.lines.filter(FILTERS[pick][1]);
  return (
    <Section title={`Open check: ${check.scope}`} sub={`Started by ${check.by}, ${check.started}. ${done} of ${check.total} checked.`}
      action={admin && <div className="flex flex-wrap gap-2"><Csv check={check} /><Button disabled={on.busy} onClick={end}>{sure ? `Finish with ${left} not checked` : "Finish"}</Button></div>}>
      <div role="progressbar" aria-label="Checked" aria-valuemin={0} aria-valuemax={check.total} aria-valuenow={done} className="h-2 overflow-hidden rounded-full bg-muted">
        <div className="h-full bg-primary transition-[width]" style={{ width: `${(100 * done) / check.total}%` }} /></div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ToggleGroup variant="outline" className="flex-wrap" aria-label="Show" value={[String(pick)]} onValueChange={(v) => v.length && setPick(Number(v[0]))}>
          {FILTERS.map(([name, test], i) => <ToggleGroupItem key={name} value={String(i)} className="h-11 bg-card px-3 aria-pressed:bg-primary aria-pressed:text-primary-foreground md:h-10">{name} ({check.lines.filter(test).length})</ToggleGroupItem>)}
        </ToggleGroup><Counts check={check} />
      </div>
      <Rows>{rows.map((x) => <Line key={x.asset} check={check} x={x} on={on} admin={admin} />)}{!rows.length && <Nothing text="Nothing here." />}</Rows>
    </Section>
  );
}

function Line({ check, x, on, admin }: { check: Check; x: CheckLine; on: Page; admin: boolean }) {
  const [asking, setAsking] = useState<"moved" | "damaged" | null>(null);
  const [note, setNote] = useState("");
  const say = (found: Finding) => {
    if (found === "moved" || found === "damaged") { setNote(""); setAsking(asking === found ? null : found); return; }
    setAsking(null);
    on.act(() => api.mark(check.id, x.asset, found));
  };
  const send = (e: FormEvent) => {
    e.preventDefault();
    on.act(async () => { const got = await api.mark(check.id, x.asset, asking!, note.trim()); setAsking(null); return got; });
  };
  return (
    <Row>
      <div className="min-w-0 flex-1 basis-60 break-words">
        <b>{x.name}</b>
        <p className="text-sm text-muted-foreground">{[x.tag, x.place, x.keeper && `kept by ${x.keeper}`].filter(Boolean).join(", ")}</p>
        {x.found && <Result x={x} />}
      </div>
      {x.settled ? <Tone tone="good">{x.settled}</Tone> : <div role="group" aria-label={`What did you find: ${x.name}`} className="flex flex-wrap gap-2">
        {SAY.map(([found, label]) => <Button key={found} size="sm" variant={(asking ?? x.found) === found ? "default" : "outline"} aria-pressed={x.found === found} className="min-h-11 md:min-h-9"
          disabled={on.busy || (found === "damaged" && on.waiting)} onClick={() => say(found)}>{label}</Button>)}
      </div>}
      {asking && <form onSubmit={send} className="flex w-full flex-wrap gap-2">
        <label htmlFor={`note-${x.asset}`} className="sr-only">{ASKS[asking]}</label>
        <Input id={`note-${x.asset}`} autoFocus required minLength={2} maxLength={asking === "moved" ? 80 : 200} className="flex-1 basis-52" value={note} placeholder={ASKS[asking]} onChange={(e) => setNote(e.target.value)} />
        <Button type="submit" disabled={on.busy || note.trim().length < 2}>Save</Button>
      </form>}
      {admin && x.found === "moved" && <Settle check={check} x={x} on={on} />}
    </Row>
  );
}

function Result({ x }: { x: CheckLine }) {
  return <p className="mt-1 flex flex-wrap items-center gap-2 text-sm"><Tone tone={x.found ? TONE[x.found] : "grey"}>{x.says}{x.note && `: ${x.note}`}</Tone><span className="text-muted-foreground">{x.by}, {x.at}</span></p>;
}

/** The admin's yes: only this changes the record. */
function Settle({ check, x, on }: { check: Check; x: CheckLine; on: Page }) {
  if (x.settled || (x.found !== "moved" && x.found !== "missing")) return null;
  return <Button variant="outline" size="sm" className="min-h-11 md:min-h-9" disabled={on.busy} aria-label={`${x.name}: ${x.found === "moved" ? "update the place" : "it was found"}`}
    onClick={() => on.act(() => api.settle(check.id, x.asset))}>{x.found === "moved" ? `Change its place to: ${x.note}` : "It was found again"}</Button>;
}

function Problems({ check, on }: { check: Check; on: Page }) {
  const found = check.lines.filter((x) => x.found && x.found !== "here");
  if (!found.length) return null;
  return <details className="w-full text-sm"><summary className="cursor-pointer font-medium text-primary">What did not match ({found.length})</summary>
    <ul className="mt-3 flex flex-col gap-3">{found.map((x) => <li key={x.asset} className="flex flex-wrap items-center justify-between gap-3">
      <div><b>{x.name}</b> <span className="text-muted-foreground">{x.tag}</span><Result x={x} /></div>
      {x.settled ? <Tone tone="good">{x.settled}</Tone> : <Settle check={check} x={x} on={on} />}
    </li>)}</ul></details>;
}

function Counts({ check }: { check: Check }) {
  return <div className="flex flex-wrap gap-2">{SAY.map(([found, label]) => check.counts[found] ? <Tone key={found} tone={TONE[found]}>{check.counts[found]} {label.toLowerCase()}</Tone> : null)}
    {!!check.counts.waiting && <Tone tone="grey">{check.counts.waiting} not checked</Tone>}</div>;
}

function Csv({ check }: { check: Check }) {
  return <a href={`/api/checks/${check.id}/csv`} download className="inline-flex min-h-11 items-center gap-2 rounded-lg border bg-card px-3 text-sm font-medium hover:bg-muted md:min-h-9"><Download className="size-4" aria-hidden />Download CSV</a>;
}
