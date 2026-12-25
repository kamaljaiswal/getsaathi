"use client";
import { type FormEvent, useState } from "react";
import { api, type Money, rupees } from "@/lib/api";
import type { Page } from "@/lib/usePage";

/** What it cost to buy, cover and repair, and where an admin writes down what is missing. */
export function Cost({ asset, money, on }: { asset: number; money: Money; on: Page }) {
  const [open, setOpen] = useState(false);
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget), text = (k: string) => String(f.get(k) ?? "").trim();
    on.act(async () => {
      const got = await api.purchase(asset, { bought: text("bought") || null, price: text("price") || null, seller: text("seller"), invoice: text("invoice") });
      for (const p of money.papers) {
        const typed = text(`paper-${p.id}`);
        if (typed !== String(p.cost ?? "")) await api.paperCost(p.id, typed || null);
      }
      setOpen(false);
      return got;
    });
  };
  return (
    <section>
      <div className="row between"><h2>Total cost of ownership</h2><button onClick={() => setOpen(!open)}>{open ? "Cancel" : "Edit cost and bill"}</button></div>
      <div className="card">
        <div className="line"><span>Purchase{money.bought && `, ${new Date(money.bought).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}`}{money.seller && `, ${money.seller}`}{money.invoice && `, bill ${money.invoice}`}</span><b>{money.price === null ? "Not recorded" : rupees(money.price)}</b></div>
        <div className="line"><span>Warranty and AMC</span><b>{rupees(money.cover)}</b></div>
        <div className="line"><span>Repairs</span><b>{rupees(money.repairs)}</b></div>
        <div className="line"><b>Total{money.price === null && " (without the price)"}</b><b>{rupees(money.total)}</b></div>
        {money.bill && <div className="line small"><a href={`/api/files/${money.bill}`} target="_blank" rel="noreferrer">See the photo of the bill</a></div>}
      </div>
      {open && <form className="card" onSubmit={save}>
        <div className="line"><label htmlFor="bought">Bought on</label><input id="bought" name="bought" type="date" defaultValue={money.bought ?? ""} /></div>
        <div className="line"><label htmlFor="price">Price (₹)</label><input id="price" name="price" type="number" min="0" step="0.01" defaultValue={money.price ?? ""} /></div>
        <div className="line"><label htmlFor="seller">Seller</label><input id="seller" name="seller" maxLength={80} defaultValue={money.seller} /></div>
        <div className="line"><label htmlFor="invoice">Bill number</label><input id="invoice" name="invoice" maxLength={40} defaultValue={money.invoice} /></div>
        {money.papers.map((p) => <div key={p.id} className="line"><label htmlFor={`paper-${p.id}`}>{p.title} (₹)</label><input id={`paper-${p.id}`} name={`paper-${p.id}`} type="number" min="0" step="0.01" defaultValue={p.cost ?? ""} /></div>)}
        <div className="line"><label htmlFor="bill">Photo of the bill</label><input id="bill" type="file" accept="image/*" disabled={on.busy} onChange={(e) => { const file = e.target.files?.[0]; if (file) on.act(() => api.invoicePhoto(asset, file)); e.target.value = ""; }} /></div>
        <div className="line"><button className="main" disabled={on.busy}>Save</button></div>
      </form>}
    </section>
  );
}
