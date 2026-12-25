"use client";
import { type FormEvent, useEffect, useRef, useState } from "react";
import type { Question } from "@/lib/api";

/** The one open question, the same as in the chat. */
export function Ask({ question, busy, onAnswer }: {
  question: Question; busy: boolean; onAnswer: (say: "yes" | "no" | "words", text?: string) => void;
}) {
  const [text, setText] = useState("");
  const box = useRef<HTMLElement>(null);
  useEffect(() => { setText(""); box.current?.focus(); }, [question.id, question.version]);
  const send = (event: FormEvent) => { event.preventDefault(); if (text.trim()) onAnswer("words", text); };
  return (
    <section ref={box} tabIndex={-1} className="ask" aria-labelledby="ask-title">
      <h2 id="ask-title">Waiting for your answer</h2>
      <p>{question.text}</p>
      {question.words && (
        <form onSubmit={send} className="row">
          <label htmlFor="answer" className="hidden">Your answer</label>
          <input id="answer" value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder="Write your answer" />
          <button className="main" disabled={busy || !text.trim()}>Send</button>
        </form>
      )}
      <div className="row">
        {question.buttons && <button className={question.words ? "" : "main"} disabled={busy} onClick={() => onAnswer("yes")}>Yes</button>}
        <button disabled={busy} onClick={() => onAnswer("no")}>{question.buttons ? "No" : "Leave it"}</button>
      </div>
    </section>
  );
}
