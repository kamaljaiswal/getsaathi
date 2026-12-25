import { type FormEvent, type ReactNode, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import type { Firm, Person, Team } from "@/lib/api";

const BOX = "h-10 w-full rounded-lg border border-input bg-card px-3 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-60";
type Props = { page: Team; busy: boolean; onCancel: () => void };
export type PersonGiven = { name: string; language: string; rank: string; number: string | null };
export type FirmGiven = { name: string; language: string; number: string | null; messages: boolean; calls: boolean };

export function EditPerson({ one, page, busy, onCancel, onSave }: Props & { one: Person; onSave: (given: PersonGiven) => void }) {
  const [name, setName] = useState(one.name);
  const [language, setLanguage] = useState(one.language);
  const [rank, setRank] = useState<string>(one.rank);
  const [number, setNumber] = useState("");
  const [off, setOff] = useState(false);
  return (
    <Frame title={`Change ${one.name}`} busy={busy} onCancel={onCancel} onSave={() => onSave({ name, language, rank, number: off ? "" : number.trim() || null })}>
      <Name value={name} set={setName} />
      <Language value={language} set={setLanguage} page={page} />
      <Field><FieldLabel htmlFor="rank">Role</FieldLabel>
        <select id="rank" className={BOX} value={rank} disabled={!one.may.rank} onChange={(e) => setRank(e.target.value)}>
          {one.rank === "owner" && <option value="owner">Owner</option>}
          <option value="admin">Admin</option><option value="staff">Staff</option>
        </select>
        {!one.may.rank && <FieldDescription>Only an owner can change somebody else&apos;s role. An owner&apos;s role stays.</FieldDescription>}
      </Field>
      <Phone page={page} reached={one.reached} may={one.may.number} value={number} set={setNumber} off={off} setOff={setOff} />
    </Frame>
  );
}

export function EditVendor({ one, page, busy, onCancel, onSave }: Props & { one: Firm; onSave: (given: FirmGiven) => void }) {
  const [name, setName] = useState(one.name);
  const [language, setLanguage] = useState(one.language);
  const [number, setNumber] = useState("");
  const [off, setOff] = useState(false);
  const [messages, setMessages] = useState(one.messages);
  const [calls, setCalls] = useState(one.calls);
  const fresh = () => { setMessages(false); setCalls(false); };      // a new number has not agreed to anything
  return (
    <Frame title={`Change ${one.name}`} busy={busy} onCancel={onCancel}
      onSave={() => onSave({ name, language, number: off ? "" : number.trim() || null, messages: !off && messages, calls: !off && calls })}>
      <Name value={name} set={setName} />
      <Language value={language} set={setLanguage} page={page} />
      <Phone page={page} reached={one.reached} may value={number} set={(v) => { setNumber(v); fresh(); }} off={off} setOff={setOff} />
      <fieldset className="flex flex-col gap-2 text-sm">
        <legend className="mb-2 font-medium">What they have agreed to</legend>
        <label className="flex items-center gap-2"><input type="checkbox" className="size-4" checked={messages} onChange={(e) => setMessages(e.target.checked)} />They agreed to get messages</label>
        <label className="flex items-center gap-2"><input type="checkbox" className="size-4" checked={calls} onChange={(e) => setCalls(e.target.checked)} />They agreed to get calls</label>
      </fieldset>
    </Frame>
  );
}

function Frame({ title, busy, onCancel, onSave, children }: { title: string; busy: boolean; onCancel: () => void; onSave: () => void; children: ReactNode }) {
  return (
    <Card className="px-5 shadow-xs">
      <form onSubmit={(e: FormEvent) => { e.preventDefault(); onSave(); }}>
        <p className="mb-4 font-semibold">{title}</p>
        <FieldGroup className="grid items-start gap-4 md:grid-cols-2">{children}</FieldGroup>
        <div className="mt-5 flex gap-2"><Button type="submit" disabled={busy}>Save</Button><Button type="button" variant="outline" onClick={onCancel}>Cancel</Button></div>
      </form>
    </Card>
  );
}

function Name({ value, set }: { value: string; set: (v: string) => void }) {
  return <Field><FieldLabel htmlFor="name">Name</FieldLabel><Input id="name" autoFocus required minLength={2} maxLength={40} value={value} onChange={(e) => set(e.target.value)} /></Field>;
}

function Language({ value, set, page }: { value: string; set: (v: string) => void; page: Team }) {
  return (
    <Field><FieldLabel htmlFor="language">Writes in</FieldLabel>
      <select id="language" className={BOX} value={value} onChange={(e) => set(e.target.value)}>{page.languages.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}</select>
      <FieldDescription>It changes by itself when they write in another language.</FieldDescription>
    </Field>
  );
}

function Phone({ page, reached, may, value, set, off, setOff }: { page: Team; reached: string; may: boolean; value: string; set: (v: string) => void; off: boolean; setOff: (v: boolean) => void }) {
  if (!page.numbers) return <Field><FieldLabel>WhatsApp number</FieldLabel><FieldDescription>This is a made-up place, so no number can be given here.</FieldDescription></Field>;
  if (!may) return <Field><FieldLabel>WhatsApp number</FieldLabel><FieldDescription>{reached}. You cannot change your own number, or another admin&apos;s unless you are an owner.</FieldDescription></Field>;
  return (
    <Field><FieldLabel htmlFor="number">New WhatsApp number</FieldLabel>
      <Input id="number" inputMode="tel" autoComplete="off" maxLength={30} value={value} disabled={off} placeholder="With the country code" onChange={(e) => set(e.target.value)} />
      <FieldDescription>Now: {reached}. Leave empty to keep it. Only approved numbers are accepted.</FieldDescription>
      {reached.startsWith("WhatsApp") && <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4" checked={off} onChange={(e) => setOff(e.target.checked)} />Disconnect this number</label>}
    </Field>
  );
}
