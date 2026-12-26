"use client";
import { type FormEvent, useState } from "react";
import { Nothing, Row, Rows, Section, Tone } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { api, type Asset } from "@/lib/api";
import type { Page } from "@/lib/usePage";

export const BOX = "h-10 w-full rounded-lg border border-input bg-card px-3 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-60";

/** What it is, who keeps it and when somebody last saw it. An admin may correct it. */
export function Details({ asset: a, on }: { asset: Asset; on: Page }) {
  const [open, setOpen] = useState(false);
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget), text = (k: string) => String(f.get(k) ?? "").trim();
    on.act(async () => {
      const got = await api.about(a.id, { name: text("name"), place: text("place"), category: text("category"), keeper: Number(text("keeper")) || null });
      setOpen(false);
      return got;
    });
  };
  const blank = <span className="text-muted-foreground">Not recorded</span>;
  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <Section title="Details" action={a.people && !a.retired && <Button variant="outline" onClick={() => setOpen(!open)}>{open ? "Cancel" : "Edit details"}</Button>}>
        {!open ? <Rows>
          <Row small><span>Category</span><span>{a.category || blank}</span></Row>
          <Row small><span>Place</span><span>{a.place || blank}</span></Row>
          <Row small><span>Kept by</span><span>{a.keeper || blank}</span></Row>
        </Rows> : <Card className="px-5 shadow-xs"><form onSubmit={save}>
          <FieldGroup className="grid gap-4 sm:grid-cols-2">
            <Field><FieldLabel htmlFor="name">Name</FieldLabel><Input id="name" name="name" required minLength={2} maxLength={80} defaultValue={a.name} /></Field>
            <Field><FieldLabel htmlFor="place">Place</FieldLabel><Input id="place" name="place" maxLength={80} defaultValue={a.place} /></Field>
            <Field><FieldLabel htmlFor="category">Category</FieldLabel><Input id="category" name="category" maxLength={40} list="categories" defaultValue={a.category} />
              <datalist id="categories">{a.categories?.map((x) => <option key={x} value={x} />)}</datalist></Field>
            <Field><FieldLabel htmlFor="keeper">Kept by</FieldLabel>
              <select id="keeper" name="keeper" className={BOX} defaultValue={a.keeper_id ?? ""}>
                <option value="">Nobody</option>{a.people?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select></Field>
          </FieldGroup>
          <Button type="submit" className="mt-5" disabled={on.busy}>Save</Button>
        </form></Card>}
      </Section>
      <Section title="Last checks">
        <Rows>
          {a.checks.map((x, i) => <Row key={i} small><Tone tone={x.tone}>{x.says}</Tone><span className="text-muted-foreground">{x.by}, {x.on}</span></Row>)}
          {!a.checks.length && <Nothing text="Nobody has checked this one yet." />}
        </Rows>
      </Section>
    </div>
  );
}
