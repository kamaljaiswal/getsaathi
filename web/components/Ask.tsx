"use client";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { Question } from "@/lib/api";

/** The one open question, the same as in the chat. Whatever it is, it can be left. */
export function Ask({ question, busy, onAnswer }: {
  question: Question; busy: boolean; onAnswer: (say: "yes" | "no" | "words", text?: string) => void;
}) {
  const [text, setText] = useState("");
  const box = useRef<HTMLHeadingElement>(null);
  useEffect(() => { setText(""); box.current?.focus(); }, [question.id, question.version]);
  const send = (event: FormEvent) => { event.preventDefault(); if (text.trim()) onAnswer("words", text); };
  const { words, buttons, quick } = question;
  return (
    <Card className="gap-3 px-5 py-4 shadow-sm ring-2 ring-primary">
      <h2 ref={box} tabIndex={-1} className="text-sm font-semibold text-primary outline-none">Waiting for your answer</h2>
      <p className="text-lg leading-snug font-medium break-words">{question.text}</p>
      <div className="flex flex-wrap items-center gap-2">
        {buttons && <Button disabled={busy} onClick={() => onAnswer("yes")}>Yes</Button>}
        {buttons && <Button variant="outline" disabled={busy} onClick={() => onAnswer("no")}>No</Button>}
        {words && (
          <form onSubmit={send} className="flex min-w-0 flex-1 basis-64 gap-2">
            <label htmlFor="answer" className="sr-only">Your answer</label>
            <Input id="answer" className="min-w-0 flex-1" value={text} maxLength={500} onChange={(e) => setText(e.target.value)} placeholder={buttons ? "Or write your answer" : "Write your answer"} />
            <Button type="submit" variant={buttons ? "outline" : "default"} disabled={busy || !text.trim()}>Send</Button>
          </form>
        )}
        {quick.map((q) => <Button key={q} variant="outline" disabled={busy} onClick={() => onAnswer("words", q)}>{q}</Button>)}
        {words && <Button variant="ghost" disabled={busy} onClick={() => onAnswer("words", "cancel")}>Leave it</Button>}
      </div>
      <p className="text-sm text-muted-foreground">The other buttons work again once you answer{words ? " or leave it" : ""}.</p>
    </Card>
  );
}
