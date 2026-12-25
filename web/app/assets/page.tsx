"use client";
import Link from "next/link";
import { useState } from "react";
import { Shell } from "@/components/Shell";
import { api, type AssetLine, rupees } from "@/lib/api";
import { usePage } from "@/lib/usePage";

const FILTERS: [string, (a: AssetLine) => boolean][] = [
  ["All", () => true], ["Broken", (a) => a.broken], ["Cover ends soon", (a) => a.ending], ["No cover", (a) => !a.cover],
];

export default function AssetsPage() {
  const on = usePage(api.assets);
  const [pick, setPick] = useState(0);
  const [words, setWords] = useState("");
  return (
    <Shell on={on} title="Assets">{() => {
      const all = on.page!.assets, money = on.me!.rank !== "staff";
      const typed = words.toLowerCase().split(/\s+/).filter(Boolean);
      const rows = all.filter(FILTERS[pick][1]).filter((a) => typed.every((w) => `${a.tag} ${a.name} ${a.place} ${a.call ?? ""}`.toLowerCase().includes(w)));
      return <>
        <header><div className="row between"><h1>Assets</h1><button className="main" disabled={on.waiting} onClick={() => on.act(api.add)}>Add an asset</button></div><p className="soft">{all.length} things to look after, and who to call first for each.</p></header>
        <div className="row filters">
          <label htmlFor="find" className="hidden">Find by name, place or vendor</label>
          <input id="find" type="search" value={words} placeholder="Find by name, place or vendor" onChange={(e) => setWords(e.target.value)} />
          {FILTERS.map(([name, test], i) => <button key={name} aria-pressed={pick === i} onClick={() => setPick(i)}>{name} ({all.filter(test).length})</button>)}
        </div>
        <div className="card">
          <table>
            <thead><tr><th scope="col">Asset</th><th scope="col">State</th><th scope="col">Call first</th><th scope="col">Cover</th>{money && <th scope="col" className="num">Total cost</th>}</tr></thead>
            <tbody>{rows.map((a) => (
              <tr key={a.id}>
                <th scope="row">{a.photo && <img className="thumb" src={`/api/pictures/${a.photo}`} alt="" loading="lazy" />}<Link href={`/asset?id=${a.id}`}>{a.name}</Link><span className="soft">{a.tag}{a.place && `, ${a.place}`}</span></th>
                <td data-name="State"><span className={`tag ${a.tone}`}>{a.state}</span></td>
                <td data-name="Call first">{a.call ?? "Nobody on record"}</td>
                <td data-name="Cover">{a.cover ?? "None"}{a.ending && <> <span className="tag warn">Ends soon</span></>}</td>
                {money && <td data-name="Total cost" className="num">{rupees(a.total ?? 0)}</td>}
              </tr>
            ))}</tbody>
          </table>
          {!rows.length && <div className="empty"><b>Nothing fits this</b></div>}
        </div>
      </>;
    }}</Shell>
  );
}
