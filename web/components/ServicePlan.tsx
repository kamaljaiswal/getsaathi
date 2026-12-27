import { type FormEvent, useState } from "react";
import { Nothing, Row, Rows, Section, Tone } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { api, type Asset } from "@/lib/api";
import type { Page } from "@/lib/usePage";

const TONE: Record<string, string> = { Overdue: "bad", "Due soon": "warn", "On time": "good" };

/** How often it is serviced and when next. An admin sets it and writes down that it was done. */
export function ServicePlan({ asset: a, on }: { asset: Asset; on: Page }) {
  const [open, setOpen] = useState(false);
  const s = a.service, admin = !!a.money;
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget), due = String(f.get("due") ?? "");
    on.act(async () => { const got = await api.service(a.id, Number(f.get("every")), due || null); setOpen(false); return got; });
  };
  return (
    <Section title="Regular service" action={admin && <Button variant="outline" onClick={() => setOpen(!open)}>{open ? "Cancel" : s ? "Change" : "Set a schedule"}</Button>}>
      <Rows>
        {s ? <>
          <Row small><span>Next due</span><span className="flex flex-wrap items-center gap-2"><b>{s.next}</b><Tone tone={TONE[s.stands]}>{s.stands}</Tone></span></Row>
          <Row small><span>How often</span><span>Every {s.every === 1 ? "month" : `${s.every} months`}</span></Row>
          <Row small><span>Last done</span><span>{s.last ?? "Not written down yet"}</span></Row>
          {admin && <Row small><Button disabled={on.busy} onClick={() => on.act(() => api.serviced(a.id))}>Mark as done today</Button>
            <Button variant="ghost" disabled={on.busy} onClick={() => on.act(() => api.service(a.id, null, null))}>Stop the schedule</Button></Row>}
        </> : <Nothing text="No regular service is set." />}
      </Rows>
      {open && <Card className="px-5 shadow-xs"><form onSubmit={save}>
        <FieldGroup className="grid gap-4 sm:grid-cols-2">
          <Field><FieldLabel htmlFor="every">Every how many months</FieldLabel><Input id="every" name="every" type="number" required min={1} max={60} defaultValue={s?.every ?? 6} /></Field>
          <Field><FieldLabel htmlFor="due">Next due on (optional)</FieldLabel><Input id="due" name="due" type="date" defaultValue={s?.due ?? ""} /></Field>
        </FieldGroup>
        <Button type="submit" className="mt-5" disabled={on.busy}>Save</Button>
      </form></Card>}
    </Section>
  );
}
