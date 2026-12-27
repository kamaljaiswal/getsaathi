import { Nothing, Row, Rows, Section } from "@/components/page";
import { Card } from "@/components/ui/card";
import { type Fact, rupees } from "@/lib/api";

/** Age, faults and money spent, before anything else. For admins. */
export function Glance({ facts }: { facts: Fact[] }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-3">
      {facts.map((f) => <Card key={f.k} className="gap-1 px-5 py-4 shadow-xs"><dt className="text-xs text-muted-foreground">{f.k}</dt><dd className="font-semibold">{f.amount === undefined ? f.v : [rupees(f.amount), f.v].filter(Boolean).join(", ")}</dd></Card>)}
    </dl>
  );
}

/** The bill and the warranty or AMC papers in one place, and what the record still lacks. */
export function Documents({ files, missing }: { files: { name: string; file: number | null }[]; missing?: string[] }) {
  return (
    <Section title="Documents">
      <Rows>
        {files.map((d, i) => <Row key={i} small><span>{d.name}</span>
          {d.file ? <a className="font-semibold text-primary hover:underline" href={`/api/files/${d.file}`} target="_blank" rel="noreferrer">Open</a> : <span className="text-muted-foreground">Not added</span>}</Row>)}
        {!files.length && <Nothing text="No papers have been added." />}
        {!!missing?.length && <Row small className="bg-muted/50"><span><b>Still missing:</b> {missing.join(", ")}.</span></Row>}
      </Rows>
    </Section>
  );
}
