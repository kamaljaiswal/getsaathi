"use client";
import { type FormEvent, useState } from "react";
import { Shell } from "@/components/Shell";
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
        <header><h1>Guidance</h1><p className="soft">What Saathi may tell people about how things are done here. It answers from this, and says so when it does not know.</p></header>
        <section>
          <h2>Common questions</h2>
          <p className="soft">A question that matches gets your answer in your words, translated if they write in another language.</p>
          {admin && <form className="card" onSubmit={save}>
            <div className="line"><label htmlFor="q">Question</label><input id="q" required minLength={3} maxLength={200} value={question} onChange={(e) => setQuestion(e.target.value)} /></div>
            <div className="line"><label htmlFor="a">Answer</label><textarea id="a" required minLength={2} maxLength={600} rows={3} value={answer} onChange={(e) => setAnswer(e.target.value)} /></div>
            <div className="line"><button className="main" disabled={on.busy}>Add this answer</button></div>
          </form>}
          <div className="card">
            {answers.map((a) => <div key={a.id} className="line">
              <div className="what"><b>{a.question}</b><p>{a.answer}</p></div>
              {admin && <button disabled={on.busy} onClick={() => confirm(`Remove "${a.question}"?`) && on.act(() => api.removeGuidance("answers", a.id))}>Remove</button>}
            </div>)}
            {!answers.length && <div className="empty"><b>No answers yet</b></div>}
          </div>
        </section>
        <section>
          <h2>Documents</h2>
          <p className="soft">A manual, a rule book or a note: PDF, text or Markdown, up to 2 MB. A scanned page cannot be read yet.</p>
          {admin && <div className="card"><div className="line">
            <label htmlFor="file">Add a document</label>
            <input id="file" type="file" accept=".pdf,.txt,.md" disabled={on.busy} onChange={(e) => { const file = e.target.files?.[0]; if (file) on.act(() => api.addDocument(file)); e.target.value = ""; }} />
          </div></div>}
          <div className="card">
            {documents.map((d) => <div key={d.id} className="line">
              <div className="what"><b>{d.title}</b></div>
              {admin && <button disabled={on.busy} onClick={() => confirm(`Remove ${d.title}?`) && on.act(() => api.removeGuidance("documents", d.id))}>Remove</button>}
            </div>)}
            {!documents.length && <div className="empty"><b>No documents yet</b></div>}
          </div>
        </section>
      </>;
    }}</Shell>
  );
}
