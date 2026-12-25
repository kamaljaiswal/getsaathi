"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback } from "react";
import { RepairCard } from "@/components/RepairCard";
import { Cost } from "@/components/Cost";
import { Shell } from "@/components/Shell";
import { api, type Paper, rupees } from "@/lib/api";
import { usePage } from "@/lib/usePage";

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
        <header>
          <Link href="/assets" className="back">Back to Assets</Link>
          <div className="row"><h1>{a.name}</h1><span className={`tag ${a.tone}`}>{a.state}</span></div>
          <p className="soft">{a.tag}{a.place && `, ${a.place}`}</p>
        </header>
        {a.photo && <img className="picture" src={`/api/pictures/${a.photo}`} alt={a.name} />}
        <div className={`call ${a.call ? "good" : "grey"}`}><b>{a.call ? `Call first: ${a.call}` : "Nobody on record to call"}</b><p>{a.why}</p></div>
        <section>
          <h2>Waiting for a repair</h2>
          <div className="card">
            {a.open.map((x) => <RepairCard key={x.id} x={x} on={on} here />)}
            {!a.open.length && <div className="empty"><p className="soft">{a.state === "Working" ? "Nothing. It works, as far as anybody has said." : "Somebody else has reported it already."}</p></div>}
          </div>
        </section>
        {a.money && <Cost asset={a.id} money={a.money} on={on} />}
        <div className="columns">
          <section className="half">
            <div className="row between"><h2>What is covered</h2><button disabled={on.waiting} onClick={() => on.act(() => api.cover(a.id))}>Add warranty or AMC</button></div>
            {a.papers.map((p, i) => <PaperCard key={i} p={p} />)}
            {!a.papers.length && <div className="card empty"><p className="soft">No warranty or AMC is on record.</p></div>}
          </section>
          <section className="half">
            <h2>History</h2>
            <div className="card">
              {a.closed.map((x) => <RepairCard key={x.id} x={x} on={on} here />)}
              {!a.closed.length && <div className="empty"><p className="soft">No finished repairs yet.</p></div>}
              {a.spent !== undefined && <div className="line"><span>Repairs so far</span><b>{rupees(a.spent)}</b></div>}
            </div>
          </section>
        </div>
      </>;
    }}</Shell>
  );
}

function PaperCard({ p }: { p: Paper }) {
  return (
    <div className="card">
      <div className="line"><b>{p.title}</b><span className={`tag ${p.soon ? "warn" : p.stands === "In force" ? "good" : "grey"}`}>{p.soon ? "Ends soon" : p.stands}</span></div>
      <div className="line small"><span>{p.from ? "Dates" : "Until"}</span><span>{p.from ? `${p.from} to ${p.to}` : p.to}</span></div>
      {p.lines.map((l) => <div key={l.k} className="line small"><span>{l.k}</span><span>{l.v}</span></div>)}
      {p.file && <div className="line small"><a href={`/api/files/${p.file}`} target="_blank" rel="noreferrer">See the photo of the paper</a></div>}
    </div>
  );
}
