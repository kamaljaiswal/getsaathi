"use client";
import { FileText, Search } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Nothing, PageHead, Row, Rows, Section } from "@/components/page";
import { Shell } from "@/components/Shell";
import { Upload } from "@/components/Upload";
import { VoiceReplies } from "@/components/VoiceReplies";
import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api, type Found } from "@/lib/api";
import { usePage } from "@/lib/usePage";

const kind = (title: string) => (title.toLowerCase().endsWith(".pdf") ? "PDF" : title.toLowerCase().endsWith(".md") ? "Markdown" : "Text");

export default function GuidancePage() {
  const on = usePage(api.guidance);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [adding, setAdding] = useState(false);
  const [sending, setSending] = useState("");
  const [many, setMany] = useState(false);
  const [table, setTable] = useState("");
  return (
    <Shell on={on} title="Guidance">{() => {
      const { answers, documents } = on.page!, admin = on.me!.rank !== "staff";
      const save = (e: FormEvent) => {
        e.preventDefault();
        on.act(async () => { const got = await api.addAnswer(question, answer); setQuestion(""); setAnswer(""); setAdding(false); return got; });
      };
      return <>
        <PageHead title="Guidance" sub="What Saathi may tell people about how things are done here. It answers from this, and says so when it does not know." />
        {admin && <VoiceReplies />}
        {admin && <Try />}
        <div className="grid items-start gap-6 xl:grid-cols-2">
          <Section title={`Common questions (${answers.length})`} sub="A question that matches gets your answer in your words."
            action={admin && <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => { setMany(!many); setAdding(false); }}>{many ? "Close" : "Upload CSV"}</Button>
              <Button variant={adding ? "outline" : "default"} onClick={() => { setAdding(!adding); setMany(false); }}>{adding ? "Cancel" : "Add an answer"}</Button>
            </div>}>
            {many && <div className="flex flex-col gap-2">
              <Upload label="Drop a CSV of answers here" hint="Two columns, question and answer. Questions already here are skipped." accept=".csv"
                busy={on.busy && !!table} working={`Reading ${table}…`}
                onFile={(file) => { setTable(file.name); on.act(async () => { try { const got = await api.addAnswers(file); setMany(false); return got; } finally { setTable(""); } }); }} />
              <a className="self-start text-sm font-medium text-primary underline underline-offset-4" href="/admin/guidance-example.csv" download>Download an example file</a>
            </div>}
            {adding && <Card className="px-5 shadow-xs"><form onSubmit={save}>
              <FieldGroup>
                <Field><FieldLabel htmlFor="q">Question</FieldLabel><Input id="q" required minLength={3} maxLength={200} value={question} onChange={(e) => setQuestion(e.target.value)} /></Field>
                <Field><FieldLabel htmlFor="a">Answer</FieldLabel><Textarea id="a" required minLength={2} maxLength={600} rows={3} value={answer} onChange={(e) => setAnswer(e.target.value)} /></Field>
              </FieldGroup>
              <Button type="submit" className="mt-5" disabled={on.busy}>Save answer</Button>
            </form></Card>}
            <Rows>
              {answers.map((a) => <Row key={a.id}>
                <div className="min-w-0 flex-1 basis-60 break-words"><p className="font-semibold">{a.question}</p><p className="text-sm text-muted-foreground">{a.answer}</p></div>
                {admin && <Remove what={`"${a.question}"`} busy={on.busy} onYes={() => on.act(() => api.removeGuidance("answers", a.id))} />}
              </Row>)}
              {!answers.length && <Nothing title="No answers yet" />}
            </Rows>
          </Section>
          <Section title={`Documents (${documents.length})`} sub="A manual, a rule book or a note. Agents look passages up by meaning, so the words need not match.">
            {admin && <Upload label="Drop a document here" hint="PDF, text or Markdown, up to 2 MB. Its text goes to Sarvam to be made searchable. A scanned page cannot be read yet." accept=".pdf,.txt,.md"
              busy={on.busy && !!sending} working={`Reading ${sending}…`}
              onFile={(file) => { setSending(file.name); on.act(async () => { try { return await api.addDocument(file); } finally { setSending(""); } }); }} />}
            <Rows>
              {documents.map((d) => <Row key={d.id}>
                <div className="flex min-w-0 flex-1 basis-60 items-center gap-3">
                  <FileText className="size-5 shrink-0 text-muted-foreground" aria-hidden />
                  <div className="min-w-0"><p className="font-semibold break-words">{d.title}</p>
                    <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground"><Badge variant="secondary" className="rounded-md">{kind(d.title)}</Badge>{d.parts} {d.parts === 1 ? "passage" : "passages"}, added {d.added}</p></div>
                </div>
                {admin && <Remove what={d.title} busy={on.busy} onYes={() => on.act(() => api.removeGuidance("documents", d.id))} />}
              </Row>)}
              {!documents.length && <Nothing title="No documents yet" />}
            </Rows>
          </Section>
        </div>
      </>;
    }}</Shell>
  );
}

/** Shows what a question would find. No model is asked, so it costs nothing and changes nothing. */
function Try() {
  const [words, setWords] = useState("");
  const [found, setFound] = useState<Found | null>(null);
  const [error, setError] = useState("");
  const look = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    try { setFound(await api.tryGuidance(words)); } catch (x) { setFound(null); setError((x as Error).message); }
  };
  const nothing = found && !found.answers.length && !found.passages.length;
  return (
    <Card className="gap-3 px-5 shadow-xs">
      <form onSubmit={look} className="flex flex-wrap items-end gap-3">
        <Field className="min-w-0 flex-1 basis-60">
          <FieldLabel htmlFor="try">Try a question</FieldLabel>
          <Input id="try" required minLength={2} maxLength={200} value={words} placeholder="When is the water tank cleaned?" onChange={(e) => { setWords(e.target.value); setFound(null); }} />
        </Field>
        <Button type="submit" variant="outline"><Search aria-hidden />See what is found</Button>
      </form>
      <div aria-live="polite" className="flex flex-col gap-2 text-sm empty:hidden">
        {error && <p className="text-destructive">{error}</p>}
        {nothing && <p className="text-muted-foreground">Nothing is written about that. Saathi would say it does not know.</p>}
        {found?.answers.map((a) => <p key={`a${a.id}`} className="rounded-lg bg-muted px-3 py-2"><b>Written answer to “{a.question}”</b><br />{a.answer}</p>)}
        {found?.passages.map((p, i) => <p key={i} className="rounded-lg bg-muted px-3 py-2 break-words"><b>From {p.title}</b><br />{p.body}</p>)}
      </div>
    </Card>
  );
}

function Remove({ what, busy, onYes }: { what: string; busy: boolean; onYes: () => void }) {
  return (
    <AlertDialog>
      <AlertDialogTrigger render={<Button variant="ghost" className="text-muted-foreground" disabled={busy} />}>Remove</AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader><AlertDialogTitle>Remove {what}?</AlertDialogTitle></AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Keep it</AlertDialogCancel>
          <AlertDialogCancel variant="destructive" onClick={onYes}>Remove</AlertDialogCancel>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
