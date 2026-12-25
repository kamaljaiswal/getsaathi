"use client";
import { useState } from "react";
import { EditPerson, EditVendor } from "@/components/Edit";
import { Nothing, PageHead, Row, Rows, Section, Tone } from "@/components/page";
import { Shell } from "@/components/Shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { usePage } from "@/lib/usePage";

const RANK = { owner: "Owner", admin: "Admin", staff: "Staff" };
const MAY: [string, string][] = [
  ["Staff", "Report a fault, follow their own reports, see assets and cover without prices, and ask to add a thing for an admin to approve."],
  ["Admin", "All that, and see costs, remind a vendor, close repairs, add assets and cover, and write the guidance."],
  ["Owner", "All that an admin may, and change admins: their role, name and number."],
];

export default function PeoplePage() {
  const on = usePage(api.team);
  const [editing, setEditing] = useState("");       // "p3" or "v2": one at a time
  const save = (work: () => ReturnType<typeof api.changePerson>) => on.act(async () => { const got = await work(); setEditing(""); return got; });
  return (
    <Shell on={on} title="People">{() => {
      const { people, vendors, languages } = on.page!;
      const spoken = (code: string) => languages.find((l) => l.code === code)?.name ?? code;
      const person = people.find((p) => `p${p.id}` === editing), firm = vendors.find((v) => `v${v.id}` === editing);
      const edit = (key: string, name: string) => <Button variant="ghost" size="sm" aria-label={`Change ${name}`} onClick={() => setEditing(key)}>Change</Button>;
      return <>
        <PageHead title="People and vendors" sub="Who Saathi knows here, and what each may do. Adding or removing somebody is not in the panel yet." />
        {person && <EditPerson key={editing} one={person} page={on.page!} busy={on.busy} onCancel={() => setEditing("")} onSave={(given) => save(() => api.changePerson(person.id, given))} />}
        {firm && <EditVendor key={editing} one={firm} page={on.page!} busy={on.busy} onCancel={() => setEditing("")} onSave={(given) => save(() => api.changeVendor(firm.id, given))} />}
        <Section title={`People (${people.length})`}>
          <Card className="gap-0 py-0 shadow-xs">
            <Table>
              <TableHeader className="bg-muted/60"><TableRow><TableHead className="px-4">Name</TableHead><TableHead>Role</TableHead><TableHead>Reached on</TableHead><TableHead className="hidden sm:table-cell">Writes in</TableHead><TableHead><span className="sr-only">Change</span></TableHead></TableRow></TableHeader>
              <TableBody>{people.map((p) => <TableRow key={p.id}>
                <TableCell className="px-4 py-3 font-semibold">{p.name}</TableCell>
                <TableCell><Badge variant={p.rank === "staff" ? "secondary" : "outline"} className="rounded-md">{RANK[p.rank]}</Badge></TableCell>
                <TableCell className="whitespace-normal">{p.reached}</TableCell>
                <TableCell className="hidden sm:table-cell">{spoken(p.language)}</TableCell>
                <TableCell className="text-right">{p.may.edit && edit(`p${p.id}`, p.name)}</TableCell>
              </TableRow>)}</TableBody>
            </Table>
          </Card>
        </Section>
        <Section title={`Vendors (${vendors.length})`} sub="A vendor gets messages only after agreeing to them.">
          <Card className="gap-0 py-0 shadow-xs">
            <Table>
              <TableHeader className="bg-muted/60"><TableRow><TableHead className="px-4">Company</TableHead><TableHead>Messages</TableHead><TableHead>Reached on</TableHead><TableHead className="hidden sm:table-cell">Writes in</TableHead><TableHead><span className="sr-only">Change</span></TableHead></TableRow></TableHeader>
              <TableBody>{vendors.map((v) => <TableRow key={v.id}>
                <TableCell className="px-4 py-3 font-semibold">{v.name}</TableCell>
                <TableCell><Tone tone={v.messages ? "good" : "grey"}>{v.messages ? "Agreed" : "Not agreed"}</Tone></TableCell>
                <TableCell className="whitespace-normal">{v.reached}</TableCell>
                <TableCell className="hidden sm:table-cell">{spoken(v.language)}</TableCell>
                <TableCell className="text-right">{edit(`v${v.id}`, v.name)}</TableCell>
              </TableRow>)}</TableBody>
            </Table>
            {!vendors.length && <Nothing title="No vendors yet" />}
          </Card>
        </Section>
        <Section title="What each role may do">
          <Rows>{MAY.map(([role, what]) => <Row key={role} className="justify-start text-sm"><b className="w-16">{role}</b><span className="min-w-0 flex-1 basis-60 text-muted-foreground">{what}</span></Row>)}</Rows>
        </Section>
      </>;
    }}</Shell>
  );
}
