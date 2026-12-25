"use client";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, Problem } from "@/lib/api";

const digits = (text: string) => text.replace(/\D/g, "");

/** Ten digits are an Indian number. Anything else is typed in full, with a plus. */
function whole(typed: string): string | null {
  const n = digits(typed);
  if (typed.trim().startsWith("+")) return n.length >= 8 && n.length <= 15 ? n : null;
  return n.length === 10 ? `91${n}` : null;
}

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
    <div className="sign">
      <section className="sign-left">
        <div className="brand big">Saathi</div>
        <p>Your things, papers and repairs in one place.</p>
        <p className="foot">Only numbers that your owner or admin has added can sign in.</p>
      </section>
      <main className="sign-right">
        {step === "number" ? (
          <form onSubmit={ask} noValidate>
            <h1 ref={title} tabIndex={-1}>Sign in</h1>
            <p>Use the number you chat with Saathi from. We will send a code to its WhatsApp.</p>
            <label htmlFor="phone">WhatsApp number</label>
            <div className="phone">
              {!typed.trim().startsWith("+") && <span aria-hidden="true">+91</span>}
              <input id="phone" type="tel" autoComplete="tel" value={typed} placeholder="10 digits" autoFocus
                aria-describedby={error ? "error" : undefined} aria-invalid={!!error} onChange={(e) => { setTyped(e.target.value); setError(""); }} />
            </div>
            {error && <div id="error" role="alert" className="box bad">{error}</div>}
            <button className="main" disabled={busy}>{busy ? "Sending…" : "Send code on WhatsApp"}</button>
          </form>
        ) : (
          <form onSubmit={enter} noValidate>
            <h1 ref={title} tabIndex={-1}>Enter the code</h1>
            <p>If the number ending in {number?.slice(-4)} is registered, a 6-digit code is on its WhatsApp now. It works for 5 minutes.</p>
            <label htmlFor="code">6-digit code</label>
            <input id="code" className="code" inputMode="numeric" autoComplete="one-time-code" value={code}
              aria-describedby={error ? "error" : undefined} aria-invalid={!!error} onChange={(e) => { setCode(digits(e.target.value).slice(0, 6)); setError(""); }} />
            {error && <div id="error" role="alert" className="box bad">{error}</div>}
            {again && <div role="status" className="box good">If the number is registered, a new code is on its way. The old one no longer works.</div>}
            <button className="main" disabled={busy}>{busy ? "Checking…" : "Sign in"}</button>
            <div className="row">
              <button type="button" className="link" disabled={busy} onClick={() => run(async () => { await api.sendCode(number!); setCode(""); setAgain(true); })}>Send a new code</button>
              <button type="button" className="link" onClick={() => { setStep("number"); setError(""); }}>Use another number</button>
            </div>
            <p className="soft">No code? Ask your admin to check that your number is added.</p>
          </form>
        )}
      </main>
    </div>
  );
}
