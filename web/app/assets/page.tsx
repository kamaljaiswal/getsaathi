"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Nothing, PageHead, Row, Rows, Section, Tone } from "@/components/page";
import { Shell } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, type AssetLine, gone, rupees } from "@/lib/api";
import { usePage } from "@/lib/usePage";

const FILTERS: [string, (a: AssetLine) => boolean][] = [
  ["All", () => true], ["Broken", (a) => a.broken], ["Cover ends soon", (a) => a.ending], ["No cover", (a) => !a.cover],
];

export default function AssetsPage() {
  const on = usePage(api.assets);
  const [pick, setPick] = useState(0);
  const [words, setWords] = useState("");
  useEffect(() => {                                         // Home's figures open the list already filtered
    const show = Number(new URLSearchParams(location.search).get("show"));
    if (FILTERS[show]) setPick(show);
  }, []);
  return (
    <Shell on={on} title="Assets">{() => {
      const all = on.page!.assets, money = on.me!.rank !== "staff";
      const typed = words.toLowerCase().split(/\s+/).filter(Boolean);
      const rows = all.filter(FILTERS[pick][1]).filter((a) => typed.every((w) => `${a.tag} ${a.name} ${a.place} ${a.call ?? ""} ${a.category} ${a.keeper} ${a.find}`.toLowerCase().includes(w)));
      return <>
        <PageHead title="Assets" sub={`${all.length} things to look after, and who to call first for each.`} action={<Button disabled={on.waiting} onClick={() => on.act(api.add)}>Add an asset</Button>} />
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="find" className="sr-only">Find by name, place, category, keeper, vendor, model, serial or bill number</label>
          <Input id="find" type="search" className="flex-1 basis-60" value={words} placeholder="Name, place, category, keeper, vendor or serial number" onChange={(e) => setWords(e.target.value)} />
          <ToggleGroup variant="outline" className="flex-wrap" aria-label="Show" value={[String(pick)]} onValueChange={(v) => v.length && setPick(Number(v[0]))}>
            {FILTERS.map(([name, test], i) => <ToggleGroupItem key={name} value={String(i)} className="h-11 bg-card px-3 aria-pressed:bg-primary aria-pressed:text-primary-foreground md:h-10">{name} ({all.filter(test).length})</ToggleGroupItem>)}
          </ToggleGroup>
        </div>
        <Card className="gap-0 py-0 shadow-xs">
          <Table>
            <TableHeader className="bg-muted/60"><TableRow className="text-xs uppercase tracking-wide [&_th]:text-muted-foreground">
              <TableHead className="px-4">Asset</TableHead><TableHead>State</TableHead><TableHead className="hidden lg:table-cell">Call first</TableHead>
              <TableHead className="hidden sm:table-cell">Cover</TableHead>{money && <TableHead className="hidden pr-4 text-right md:table-cell">Total cost</TableHead>}
            </TableRow></TableHeader>
            <TableBody>{rows.map((a) => (
              <TableRow key={a.id} className="relative">
                <TableCell className="px-4 py-3 whitespace-normal">
                  <div className="flex items-center gap-3">
                    {a.photo && <img className="h-12 w-16 shrink-0 rounded-md object-cover" src={`/api/pictures/${a.photo}`} alt="" loading="lazy" />}
                    <div><Link href={`/asset?id=${a.id}`} className="font-semibold after:absolute after:inset-0 hover:text-primary hover:underline">{a.name}</Link>
                      <div className="text-sm text-muted-foreground">{[a.tag, a.place, a.category].filter(Boolean).join(", ")}</div>
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-sm sm:hidden">{a.cover ?? <span className="text-muted-foreground">{a.ended ?? "No cover"}</span>}{a.ending && <Tone tone="warn">Ends soon</Tone>}</div></div>
                  </div>
                </TableCell>
                <TableCell><Tone tone={a.state === "Working" ? "good" : a.tone}>{a.state}</Tone></TableCell>
                <TableCell className="hidden lg:table-cell">{a.call ?? <span className="text-muted-foreground">Nobody on record</span>}</TableCell>
                <TableCell className="hidden whitespace-normal sm:table-cell">{a.cover ?? <span className="text-muted-foreground">{a.ended ?? "None"}</span>}{a.ending && <> <Tone tone="warn">Ends soon</Tone></>}</TableCell>
                {money && <TableCell className="hidden pr-4 text-right tabular-nums md:table-cell">{rupees(a.total ?? 0)}</TableCell>}
              </TableRow>
            ))}</TableBody>
          </Table>
          {!rows.length && <Nothing title="Nothing fits this" />}
        </Card>
        {on.page!.retired.length > 0 && <Section title={`Retired (${on.page!.retired.length})`}>
          <Rows>{on.page!.retired.map((x) => <Row key={x.id} small>
            <Link href={`/asset?id=${x.id}`} className="font-semibold hover:text-primary hover:underline">{x.name}, {x.tag}</Link>
            <span className="text-muted-foreground">{gone(x)}</span>
          </Row>)}</Rows>
        </Section>}
      </>;
    }}</Shell>
  );
}
