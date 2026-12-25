"use client";
import { Nothing, PageHead, Rows, Section } from "@/components/page";
import { RepairCard } from "@/components/RepairCard";
import { Shell } from "@/components/Shell";
import { api } from "@/lib/api";
import { usePage } from "@/lib/usePage";

export default function RepairsPage() {
  const on = usePage(api.repairs);
  return (
    <Shell on={on} title="Repairs">{() => {
      const { open, closed } = on.page!, staff = on.me!.rank === "staff";
      return <>
        <PageHead title="Repairs" sub={`${open.length} open${closed.length ? `, ${closed.length === 20 ? "the last 20" : closed.length} closed` : ""}.${staff ? " These are the ones you reported." : ""}`} />
        <Section title="Open">
          <Rows>
            {open.map((x) => <RepairCard key={x.id} x={x} on={on} />)}
            {!open.length && <Nothing title="Nothing is waiting for a repair" text="Write to Saathi on WhatsApp when something is broken." />}
          </Rows>
        </Section>
        {closed.length > 0 && <Section title="Closed"><Rows>{closed.map((x) => <RepairCard key={x.id} x={x} on={on} />)}</Rows></Section>}
      </>;
    }}</Shell>
  );
}
