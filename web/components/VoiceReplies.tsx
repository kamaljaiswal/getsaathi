"use client";
import { useEffect, useState } from "react";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";

/** Whether a reply to a voice note can also be heard. Off until an admin switches it on. */
export function VoiceReplies() {
  const [on, setOn] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.voiceReplies().then((got) => setOn(got.on)).catch((x) => setError((x as Error).message)); }, []);
  const change = async (next: boolean) => {
    setError("");
    try { setOn((await api.setVoiceReplies(next)).on); } catch (x) { setError((x as Error).message); }
  };
  return (
    <Card className="gap-1 px-5 shadow-xs">
      <label className="flex min-h-11 items-center gap-3 text-sm font-medium">
        <input type="checkbox" className="size-5 accent-primary" checked={!!on} disabled={on === null} onChange={(e) => change(e.target.checked)} />
        Read replies aloud after a voice note
      </label>
      <p className="text-sm text-muted-foreground">Off: replies are text only. On: the text stays, and can also be heard. On WhatsApp an audio message follows it; in the simulation it has a Hear it button. The reply goes to Sarvam to be spoken.</p>
      {error && <p className="text-sm text-destructive">{error}</p>}
    </Card>
  );
}
