"use client";
import { Nothing, PageHead, Rows, Section } from "@/components/page";
import { RepairCard } from "@/components/RepairCard";
import { Shell } from "@/components/Shell";
import { api, type Repair } from "@/lib/api";
import { usePage } from "@/lib/usePage";

export default function RepairsPage() {
  const on = usePage(api.repairs);
  return (
    <Shell on={on} title="Repairs">{() => {
      const { open, closed } = on.page!, staff = on.me!.rank === "staff";
      const card = (x: Repair) => <RepairCard key={x.id} x={x} on={on} />;
      const yours = open.filter((x) => x.need), theirs = open.filter((x) => !x.need);
      return <>
        <PageHead title="Repairs" sub={`${open.length} open${closed.length ? `, ${closed.length === 20 ? "the last 20" : closed.length} closed` : ""}.${staff ? " These are the ones you reported." : ""}`} />
        {!open.length && <Rows><Nothing title="Nothing is waiting for a repair" text="Write to Saathi on WhatsApp when something is broken." /></Rows>}
        {yours.length > 0 && <Section title={`Needs you (${yours.length})`}><Rows>{yours.map(card)}</Rows></Section>}
        {theirs.length > 0 && <Section title={staff ? "Open" : `With the vendor (${theirs.length})`}><Rows>{theirs.map(card)}</Rows></Section>}
        {closed.length > 0 && <Section title="Closed"><Rows>{closed.map(card)}</Rows></Section>}
      </>;
    }}</Shell>
  );
}
