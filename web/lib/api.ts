// The only file that talks to the server. The sign-in cookie is HttpOnly: no script can read it.
export type Brand = { logo: string; colour: string; dark: string };
export type Me = { brand: Brand | null; name: string; rank: "owner" | "admin" | "staff"; place: string; simulation: boolean };
export type Question = { id: number; version: number; text: string; about: number | null; words: boolean; buttons: boolean; quick: string[] };
export type Need = { id: number; kind: string; tone: "good" | "warn" | "bad"; title: string; text: string; remind: string | null; ask: boolean };
export type Coming = { when: string; title: string; text: string; asset: number };
export type Sent = { id: number; title: string; status: string; text: string };
export type Home = {
  day: string; hour: number; question: Question | null;
  counts?: { assets: number; open: number; ending: number; uncovered: number };   // managers
  figures?: { year: number; total: number; spent: number; closed: number; month: number; most: { id: number; name: string; n: number; paid: number }[] };      // managers
  needs?: Need[]; coming?: Coming[]; changed?: { at: string; text: string }[];   // managers
  sent?: Sent[];                                                                 // staff
};
export type Repair = {
  id: number; asset: number; name: string; problem: string; step: number; done: boolean; text: string; vendor: string | null;
  remind: string | null; close: boolean; sent: { tone: Need["tone"] | "grey"; text: string } | null; need?: { kind: string; tone: string } | null; ask?: boolean; amount?: number | null; though_covered?: boolean;     // the last two: closed ones, for managers
};
export type State = { state: string; tone: string };
export type AssetLine = State & {
  id: number; tag: string; name: string; place: string; category: string; keeper: string; photo: string | null; broken: boolean; find: string; call: string | null; cover: string | null; ended: string | null; ending: boolean; spent?: number; total?: number;
};
export type Gone = { id: number; tag: string; name: string; how: string; on: string; amount?: number | null };
export type Paper = { title: string; stands: string; from: string | null; to: string; file: number | null; soon: boolean; lines: { k: string; v: string }[] };
export type Read = { bought?: string; price?: string; seller?: string; invoice?: string; model?: string; serial?: string };
export type Money = {
  bought: string | null; price: number | null; seller: string; invoice: string; model: string; serial: string; bill: number | null; cover: number; repairs: number; total: number;
  papers: { id: number; title: string; cost: number | null }[];
};
export type Fact = { k: string; v: string; amount?: number };
export type Service = { every: number; due: string; next: string; stands: string; last: string | null };
export type Asset = State & {
  id: number; tag: string; name: string; place: string; photo: string | null; call: string | null; why: string; papers: Paper[]; open: Repair[]; closed: Repair[]; spent?: number; money?: Money;
  model: string; serial: string; bought: string | null; life: Moment[];
  service: Service | null; documents: { name: string; file: number | null }[]; glance?: Fact[]; missing?: string[];      // the last two: for admins
  retired: Gone | null; category: string; keeper: string; checks: Seen[]; keeper_id?: number | null; people?: { id: number; name: string }[]; categories?: string[];      // the last three: for admins
};
export type Moment = { on: string; what: string; tone: string; amount?: number | null };       // the amount: for admins
export type Seen = { says: string; tone: string; by: string; on: string };
export type Finding = "here" | "moved" | "missing" | "damaged";
export type CheckLine = { asset: number; tag: string; name: string; place: string; category: string; keeper: string; found: Finding | null; says: string; note: string; by: string; at: string; settled: string };
export type Check = { id: number; scope: string; started: string; by: string; ended: string; counts: Partial<Record<Finding | "waiting", number>>; total: number; lines: CheckLine[] };
export type Checks = { now: Check | null; before: Check[]; places: string[]; categories: string[] };
export type Repairs = { open: Repair[]; closed: Repair[] };
export type Guidance = { answers: { id: number; question: string; answer: string }[]; documents: { id: number; title: string; parts: number; added: string }[] };
export type Found = { answers: Guidance["answers"]; passages: { title: string; body: string }[] };
export type Person = { id: number; name: string; rank: Me["rank"]; reached: string; language: string; may: { edit: boolean; rank: boolean; number: boolean } };
export type Firm = { id: number; name: string; reached: string; messages: boolean; calls: boolean; language: string };
export type Team = { people: Person[]; vendors: Firm[]; languages: { code: string; name: string }[]; numbers: boolean };
export type Report = { id: number; week: string; state: "making" | "ready" | "failed"; again: boolean; asked: string; done: string; by: string; totals: { reported: number; fixed: number; still_open: number; spent: number } };
export type Look = { name: string; line: string; colour: string; logo: string; own_logo: boolean; weekly: boolean };
export type Reports = { on: boolean; look: Look; reports: Report[] };
export type Told = { question: Question | null; told: string[] };

export class Problem extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function call<T>(path: string, body?: object): Promise<T> {
  let r: Response;
  try {
    const file = body instanceof Blob;                                   // a file is sent as it is
    r = await fetch(path, body
      ? { method: "POST", headers: { "Content-Type": file ? "application/octet-stream" : "application/json", "X-Saathi": "1" }, body: file ? body : JSON.stringify(body) }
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
  assets: () => call<{ assets: AssetLine[]; retired: Gone[]; question: Question | null }>("/api/assets"),
  asset: (id: string) => call<Asset & { question: Question | null }>(`/api/assets/${encodeURIComponent(id)}`),
  repairs: () => call<Repairs & { question: Question | null }>("/api/repairs"),
  guidance: () => call<Guidance & { question: Question | null }>("/api/guidance"),
  tryGuidance: (q: string) => call<Found>(`/api/guidance/try?q=${encodeURIComponent(q)}`),
  team: () => call<Team & { question: Question | null }>("/api/team"),
  changePerson: (id: number, given: { name: string; language: string; rank: string; number: string | null }) => call<Told>(`/api/team/people/${id}`, given),
  changeVendor: (id: number, given: { name: string; language: string; number: string | null; messages: boolean; calls: boolean }) => call<Told>(`/api/team/vendors/${id}`, given),
  voiceReplies: () => call<{ on: boolean }>("/api/voice-replies"),
  setVoiceReplies: (on: boolean) => call<{ on: boolean }>("/api/voice-replies", { on }),
  addAnswer: (question: string, answer: string) => call<Told>("/api/guidance/answers", { question, answer }),
  addAnswers: (file: File) => call<Told>(`/api/guidance/answers/csv?name=${encodeURIComponent(file.name)}`, file),
  addDocument: (file: File) => call<Told>(`/api/guidance/documents?name=${encodeURIComponent(file.name)}`, file),
  removeGuidance: (what: "answers" | "documents", id: number) => call<Told>(`/api/guidance/${what}/${id}/remove`, {}),
  purchase: (id: number, given: { bought: string | null; price: string | null; seller: string; invoice: string; model: string; serial: string }) => call<Told>(`/api/assets/${id}/purchase`, given),
  paperCost: (id: number, cost: string | null) => call<Told>(`/api/contracts/${id}/cost`, { cost }),
  bill: (id: number, file: File) => call<Told & { read: Read }>(`/api/assets/${id}/invoice`, file),
  checks: () => call<Checks & { question: Question | null }>("/api/checks"),
  startCheck: (given: { place: string | null; category: string | null }) => call<Told>("/api/checks", given),
  mark: (check: number, asset: number, found: Finding, note = "") => call<Told>(`/api/checks/${check}/lines/${asset}`, { found, note }),
  settle: (check: number, asset: number) => call<Told>(`/api/checks/${check}/lines/${asset}/settle`, {}),
  endCheck: (check: number) => call<Told>(`/api/checks/${check}/end`, {}),
  service: (id: number, every: number | null, due: string | null) => call<Told>(`/api/assets/${id}/service`, { every, due }),
  serviced: (id: number) => call<Told>(`/api/assets/${id}/service/done`, {}),
  about: (id: number, given: { name: string; place: string; category: string; keeper: number | null }) => call<Told>(`/api/assets/${id}/about`, given),
  reports: () => call<Reports & { question: Question | null }>("/api/reports"),
  makeReport: () => call<Told>("/api/reports", {}),
  saveLook: (given: { name: string; line: string; colour: string; weekly: boolean }) => call<Told>("/api/reports/look", given),
  saveLogo: (file: File) => call<Told>("/api/reports/logo", file),
  removeLogo: () => call<Told>("/api/reports/logo/remove", {}),
  sendCode: (number: string) => call("/api/signin/code", { number }),
  signIn: (number: string, code: string) => call("/api/signin", { number, code }),
  signOut: () => call("/api/signout", {}),
  begin: (what: "close" | "remind" | "ask", complaint: number) => call<Told>("/api/questions", { do: what, complaint }),
  add: () => call<Told>("/api/questions", { do: "add" }),
  cover: (asset: number) => call<Told>("/api/questions", { do: "cover", asset }),
  retire: (asset: number) => call<Told>("/api/questions", { do: "retire", asset }),
  bringBack: (asset: number) => call<Told>(`/api/assets/${asset}/back`, {}),
  answer: (q: Question, say: "yes" | "no" | "words", text = "") =>
    call<Told>(`/api/questions/${q.id}`, { version: q.version, say, text }),
};

export const rupees = (n: number) => `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
/** "Sold for ₹5,000 on 26 Dec 2026" */
export const gone = (x: Gone) => `${x.how[0].toUpperCase()}${x.how.slice(1)}${x.amount ? ` for ${rupees(x.amount)}` : ""} on ${x.on}`;
