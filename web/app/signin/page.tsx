"use client";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Mark } from "@/components/Mark";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { api, Problem } from "@/lib/api";

const digits = (text: string) => text.replace(/\D/g, "");

/** Ten digits are an Indian number. Anything else is typed in full, with a plus. */
function whole(typed: string): string | null {
  const n = digits(typed);
  if (typed.trim().startsWith("+")) return n.length >= 8 && n.length <= 15 ? n : null;
  return n.length === 10 ? `91${n}` : null;
}

const STEPS = [
  ["You say what is broken", "On WhatsApp or a call, in your own language"],
  ["It checks who must fix it", "Warranty or yearly contract, then it asks you"],
  ["The vendor is told", "And reminded, until it is fixed"],
];

export default function SignIn() {
  const [step, setStep] = useState<"number" | "code">("number");
  const [typed, setTyped] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [again, setAgain] = useState(false);
  const [busy, setBusy] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);
  const number = whole(typed);
  const first = useRef(true);

  useEffect(() => {
    if (first.current) first.current = false;
    else title.current?.focus();
  }, [step]);

  async function run(work: () => Promise<void>) {
    if (busy) return;
    setBusy(true); setError(""); setAgain(false);
    try { await work(); } catch (e) { setError((e as Problem).message); }
    setBusy(false);
  }
  const ask = (event: FormEvent) => {
    event.preventDefault();
    if (!number) return setError("Enter all 10 digits. For a number outside India, start with + and the country code.");
    run(async () => { await api.sendCode(number); setCode(""); setStep("code"); });
  };
  const enter = (event: FormEvent) => {
    event.preventDefault();
    if (code.length !== 6) return setError("The code has 6 digits.");
    run(async () => { await api.signIn(number!, code); location.replace("/admin/"); });
  };

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <section className="flex flex-col gap-3 bg-primary/8 p-6 text-lg text-muted-foreground md:basis-2/5 md:p-14">
        <div className="flex items-center gap-3 font-heading text-4xl font-bold text-foreground"><Mark className="size-11" />Asset Saathi</div>
        <p>Your things, papers and repairs in one place.</p>
        <ol className="mt-6 hidden flex-col gap-3 text-base md:flex">
          {STEPS.map(([what, how], n) => (
            <li key={what} className="flex gap-3 rounded-xl bg-card p-4 shadow-xs">
              <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-primary/10 font-bold text-primary">{n + 1}</span>
              <span><b className="block text-foreground">{what}</b><span className="text-sm">{how}</span></span>
            </li>
          ))}
        </ol>
        <p className="mt-auto hidden text-sm md:block">Only numbers that your owner or admin has added can sign in.</p>
        <a href="/simulation" className="self-start text-base underline">Just looking? Try the simulation</a>
      </section>
      <main className="flex min-w-0 flex-1 items-start justify-center px-5 py-8 md:items-center md:p-14">
        <Card className="w-full max-w-md p-6 shadow-sm">
          {step === "number" ? (
            <form onSubmit={ask} noValidate className="flex flex-col gap-4">
              <h1 ref={title} tabIndex={-1} className="text-3xl font-bold outline-none">Sign in</h1>
              <p className="text-base text-muted-foreground">Use the number you chat with Saathi from. We will send a code to its WhatsApp.</p>
              <Field data-invalid={!!error}>
                <FieldLabel htmlFor="phone">WhatsApp number</FieldLabel>
                <div className="flex items-center gap-3 text-lg font-medium">
                  {!typed.trim().startsWith("+") && <span aria-hidden="true">+91</span>}
                  <Input id="phone" type="tel" autoComplete="tel" value={typed} placeholder="10 digits" autoFocus className="h-12 text-lg md:h-12 md:text-lg"
                    aria-describedby={error ? "error" : undefined} aria-invalid={!!error} onChange={(e) => { setTyped(e.target.value); setError(""); }} />
                </div>
              </Field>
              {error && <Alert id="error" variant="danger">{error}</Alert>}
              <Button type="submit" className="h-12 md:h-12" disabled={busy}>{busy && <Spinner />}{busy ? "Sending…" : "Send code on WhatsApp"}</Button>
            </form>
          ) : (
            <form onSubmit={enter} noValidate className="flex flex-col gap-4">
              <h1 ref={title} tabIndex={-1} className="text-3xl font-bold outline-none">Enter the code</h1>
              <p className="text-base text-muted-foreground">If the number ending in {number?.slice(-4)} is registered, a 6-digit code is on its WhatsApp now. It works for 5 minutes.</p>
              <Field data-invalid={!!error}>
                <FieldLabel htmlFor="code">6-digit code</FieldLabel>
                <Input id="code" inputMode="numeric" autoComplete="one-time-code" value={code} className="h-12 text-lg tracking-[0.3em] md:h-12 md:text-lg"
                  aria-describedby={error ? "error" : undefined} aria-invalid={!!error} onChange={(e) => { setCode(digits(e.target.value).slice(0, 6)); setError(""); }} />
              </Field>
              {error && <Alert id="error" variant="danger">{error}</Alert>}
              {again && <Alert role="status" variant="success">If the number is registered, a new code is on its way. The old one no longer works.</Alert>}
              <Button type="submit" className="h-12 md:h-12" disabled={busy}>{busy && <Spinner />}{busy ? "Checking…" : "Sign in"}</Button>
              <div className="flex flex-wrap gap-4">
                <Button type="button" variant="link" className="px-0" disabled={busy} onClick={() => run(async () => { await api.sendCode(number!); setCode(""); setAgain(true); })}>Send a new code</Button>
                <Button type="button" variant="link" className="px-0" onClick={() => { setStep("number"); setError(""); }}>Use another number</Button>
              </div>
              <p className="text-sm text-muted-foreground">No code? Ask your admin to check that your number is added.</p>
            </form>
          )}
        </Card>
      </main>
    </div>
  );
}
