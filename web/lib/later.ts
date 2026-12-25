// "Later" sets a line aside until tomorrow, on this device only. The repair itself does not change.
const KEY = "saathi-later";
const today = () => new Date().toDateString();

export function setAside(): string[] {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return kept.day === today() ? kept.what : [];
  } catch { return []; }
}

export function keepAside(what: string[]): string[] {
  try { localStorage.setItem(KEY, JSON.stringify({ day: today(), what })); } catch { /* a private window */ }
  return what;
}
