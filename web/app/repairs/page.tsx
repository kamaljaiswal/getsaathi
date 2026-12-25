"use client";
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
        <header><h1>Repairs</h1><p className="soft">{open.length} open{closed.length ? `, ${closed.length === 20 ? "the last 20" : closed.length} closed` : ""}.{staff && " These are the ones you reported."}</p></header>
        <section>
          <h2>Open</h2>
          <div className="card">
            {open.map((x) => <RepairCard key={x.id} x={x} on={on} />)}
            {!open.length && <div className="empty"><b>Nothing is waiting for a repair</b><p className="soft">Write to Saathi on WhatsApp when something is broken.</p></div>}
          </div>
        </section>
        {closed.length > 0 && <section><h2>Closed</h2><div className="card">{closed.map((x) => <RepairCard key={x.id} x={x} on={on} />)}</div></section>}
      </>;
    }}</Shell>
  );
}
