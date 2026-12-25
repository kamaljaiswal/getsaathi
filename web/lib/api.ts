// The only file that talks to the server. The sign-in cookie is HttpOnly: no script can read it.
export type Me = { name: string; rank: "owner" | "admin" | "staff"; place: string; simulation: boolean };
export type Question = { id: number; version: number; text: string; about: number | null; words: boolean; buttons: boolean };
export type Need = { id: number; kind: string; tone: "good" | "warn" | "bad"; title: string; text: string; remind: string | null };
export type Coming = { when: string; title: string; text: string };
export type Sent = { id: number; title: string; status: string; text: string };
export type Home = {
  day: string; hour: number; question: Question | null;
  needs?: Need[]; coming?: Coming[]; changed?: { at: string; text: string }[];   // managers
  sent?: Sent[];                                                                 // staff
};
export type Told = { question: Question | null; told: string[] };

export class Problem extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function call<T>(path: string, body?: object): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body
      ? { method: "POST", headers: { "Content-Type": "application/json", "X-Saathi": "1" }, body: JSON.stringify(body) }
      : { cache: "no-store" });
  } catch {
    throw new Problem("There is no connection. Please try again.", 0);
  }
  const got = await r.json().catch(() => ({}));
  if (!r.ok) throw new Problem(typeof got.detail === "string" ? got.detail : "That did not work. Please try again.", r.status);
  return got as T;
}

export const api = {
  me: () => call<Me>("/api/me"),
  home: () => call<Home>("/api/home"),
  sendCode: (number: string) => call("/api/signin/code", { number }),
  signIn: (number: string, code: string) => call("/api/signin", { number, code }),
  signOut: () => call("/api/signout", {}),
  begin: (what: "close" | "remind", complaint: number) => call<Told>("/api/questions", { do: what, complaint }),
  answer: (q: Question, say: "yes" | "no" | "words", text = "") =>
    call<Told>(`/api/questions/${q.id}`, { version: q.version, say, text }),
};
