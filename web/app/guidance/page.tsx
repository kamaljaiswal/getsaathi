"use client";
import { type FormEvent, useState } from "react";
import { Nothing, PageHead, Row, Rows, Section } from "@/components/page";
import { Shell } from "@/components/Shell";
import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";
import { usePage } from "@/lib/usePage";

export default function GuidancePage() {
  const on = usePage(api.guidance);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  return (
    <Shell on={on} title="Guidance">{() => {
      const { answers, documents } = on.page!, admin = on.me!.rank !== "staff";
      const save = (e: FormEvent) => {
        e.preventDefault();
        on.act(async () => { const got = await api.addAnswer(question, answer); setQuestion(""); setAnswer(""); return got; });
      };
      return <>
        <PageHead title="Guidance" sub="What Saathi may tell people about how things are done here. It answers from this, and says so when it does not know." />
        <Section title="Common questions" sub="A question that matches gets your answer in your words, translated if they write in another language.">
          {admin && <Card className="px-5 shadow-xs"><form onSubmit={save}>
            <FieldGroup>
              <Field><FieldLabel htmlFor="q">Question</FieldLabel><Input id="q" required minLength={3} maxLength={200} value={question} onChange={(e) => setQuestion(e.target.value)} /></Field>
              <Field><FieldLabel htmlFor="a">Answer</FieldLabel><Textarea id="a" required minLength={2} maxLength={600} rows={3} value={answer} onChange={(e) => setAnswer(e.target.value)} /></Field>
            </FieldGroup>
            <Button type="submit" className="mt-5" disabled={on.busy}>Add this answer</Button>
          </form></Card>}
          <Rows>
            {answers.map((a) => <Row key={a.id}>
              <div className="min-w-0 flex-1 basis-80 break-words"><b>{a.question}</b><p>{a.answer}</p></div>
              {admin && <Remove what={`"${a.question}"`} busy={on.busy} onYes={() => on.act(() => api.removeGuidance("answers", a.id))} />}
            </Row>)}
            {!answers.length && <Nothing title="No answers yet" />}
          </Rows>
        </Section>
        <Section title="Documents" sub="A manual, a rule book or a note: PDF, text or Markdown, up to 2 MB. A scanned page cannot be read yet.">
          {admin && <Rows><Row>
            <label htmlFor="file" className="font-semibold">Add a document</label>
            <Input id="file" type="file" className="max-w-xs" accept=".pdf,.txt,.md" disabled={on.busy} onChange={(e) => { const file = e.target.files?.[0]; if (file) on.act(() => api.addDocument(file)); e.target.value = ""; }} />
          </Row></Rows>}
          <Rows>
            {documents.map((d) => <Row key={d.id}>
              <b className="min-w-0 flex-1 break-words">{d.title}</b>
              {admin && <Remove what={d.title} busy={on.busy} onYes={() => on.act(() => api.removeGuidance("documents", d.id))} />}
            </Row>)}
            {!documents.length && <Nothing title="No documents yet" />}
          </Rows>
        </Section>
      </>;
    }}</Shell>
  );
}

function Remove({ what, busy, onYes }: { what: string; busy: boolean; onYes: () => void }) {
  return (
    <AlertDialog>
      <AlertDialogTrigger render={<Button variant="outline" disabled={busy} />}>Remove</AlertDialogTrigger>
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
