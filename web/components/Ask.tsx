"use client";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { Question } from "@/lib/api";

/** The one open question, the same as in the chat. */
export function Ask({ question, busy, onAnswer }: {
  question: Question; busy: boolean; onAnswer: (say: "yes" | "no" | "words", text?: string) => void;
}) {
  const [text, setText] = useState("");
  const box = useRef<HTMLHeadingElement>(null);
  useEffect(() => { setText(""); box.current?.focus(); }, [question.id, question.version]);
  const send = (event: FormEvent) => { event.preventDefault(); if (text.trim()) onAnswer("words", text); };
  return (
    <Card className="gap-3 px-5 shadow-sm ring-2 ring-primary">
      <h2 ref={box} tabIndex={-1} className="text-lg font-semibold outline-none">Waiting for your answer</h2>
      <p className="text-base break-words">{question.text}</p>
      {question.words && (
        <form onSubmit={send} className="flex flex-wrap gap-2">
          <label htmlFor="answer" className="sr-only">Your answer</label>
          <Input id="answer" className="flex-1 basis-52" value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder="Write your answer" />
          <Button type="submit" disabled={busy || !text.trim()}>Send</Button>
        </form>
      )}
      <div className="flex flex-wrap gap-2">
        {question.buttons && <Button variant={question.words ? "outline" : "default"} disabled={busy} onClick={() => onAnswer("yes")}>Yes</Button>}
        <Button variant="outline" disabled={busy} onClick={() => onAnswer("no")}>{question.buttons ? "No" : "Leave it"}</Button>
      </div>
    </Card>
  );
}
