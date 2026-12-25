"use client";
import { type FormEvent, type ReactNode, useState } from "react";
import { Row, Rows, Section } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { api, type Money, type Read, rupees } from "@/lib/api";
import type { Page } from "@/lib/usePage";

/** What it cost to buy, cover and repair, and where an admin writes down what is missing. */
export function Cost({ asset, money, on }: { asset: number; money: Money; on: Page }) {
  const [open, setOpen] = useState(false);
  const [read, setRead] = useState<{ n: number; found: Read }>({ n: 0, found: {} });      // what was read from a bill, to check
  const filled = { bought: money.bought ?? "", price: String(money.price ?? ""), seller: money.seller, invoice: money.invoice, model: money.model, serial: money.serial, ...read.found };
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget), text = (k: string) => String(f.get(k) ?? "").trim();
    on.act(async () => {
      const got = await api.purchase(asset, { bought: text("bought") || null, price: text("price") || null, seller: text("seller"), invoice: text("invoice"), model: text("model"), serial: text("serial") });
      for (const p of money.papers) {
        const typed = text(`paper-${p.id}`);
        if (typed !== String(p.cost ?? "")) await api.paperCost(p.id, typed || null);
      }
      setOpen(false);
      setRead({ n: read.n, found: {} });
      return got;
    });
  };
  const bought = money.bought && new Date(money.bought).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  return (
    <Section title="Total cost of ownership" action={<Button variant="outline" onClick={() => setOpen(!open)}>{open ? "Cancel" : "Edit cost and bill"}</Button>}>
      <Rows className="tabular-nums">
        <Row><span>Purchase{bought && `, ${bought}`}{money.seller && `, ${money.seller}`}{money.invoice && `, bill ${money.invoice}`}</span><b>{money.price === null ? "Not recorded" : rupees(money.price)}</b></Row>
        <Row><span>Warranty and AMC</span><b>{rupees(money.cover)}</b></Row>
        <Row><span>Repairs</span><b>{rupees(money.repairs)}</b></Row>
        <Row className="bg-muted/50 text-base"><b>Total{money.price === null && " (without the price)"}</b><b>{rupees(money.total)}</b></Row>
        {(money.model || money.serial) && <Row small><span>Model and serial number</span><span>{[money.model, money.serial].filter(Boolean).join(", ")}</span></Row>}
        {money.bill && <Row small><a className="font-semibold text-primary hover:underline" href={`/api/files/${money.bill}`} target="_blank" rel="noreferrer">See the bill</a></Row>}
        <Row>
          <label htmlFor="bill" className="flex items-center gap-2 font-semibold">{on.busy && <Spinner />}{on.busy ? "Reading, about half a minute…" : "Add the bill, to fill these in (PDF or photo)"}</label>
          <Input id="bill" type="file" className="max-w-xs" accept="image/*,.pdf" disabled={on.busy} onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) on.act(async () => { const got = await api.bill(asset, file); setRead((was) => ({ n: was.n + 1, found: got.read })); setOpen(true); return got; });
          }} />
        </Row>
      </Rows>
      {open && <Card className="px-5 shadow-xs"><form key={read.n} onSubmit={save}>
        <FieldGroup className="grid sm:grid-cols-2">
          <Line id="bought" label="Bought on"><Input id="bought" name="bought" type="date" defaultValue={filled.bought} /></Line>
          <Line id="price" label="Price (₹)"><Input id="price" name="price" type="number" min="0" step="0.01" defaultValue={filled.price} /></Line>
          <Line id="seller" label="Seller"><Input id="seller" name="seller" maxLength={80} defaultValue={filled.seller} /></Line>
          <Line id="invoice" label="Bill number"><Input id="invoice" name="invoice" maxLength={40} defaultValue={filled.invoice} /></Line>
          <Line id="model" label="Model"><Input id="model" name="model" maxLength={60} defaultValue={filled.model} /></Line>
          <Line id="serial" label="Serial number"><Input id="serial" name="serial" maxLength={60} defaultValue={filled.serial} /></Line>
          {money.papers.map((p) => <Line key={p.id} id={`paper-${p.id}`} label={`${p.title} (₹)`}><Input id={`paper-${p.id}`} name={`paper-${p.id}`} type="number" min="0" step="0.01" defaultValue={p.cost ?? ""} /></Line>)}
        </FieldGroup>
        <Button type="submit" className="mt-5" disabled={on.busy}>Save</Button>
      </form></Card>}
    </Section>
  );
}

function Line({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return <Field><FieldLabel htmlFor={id}>{label}</FieldLabel>{children}</Field>;
}
