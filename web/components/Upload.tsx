import { UploadCloud } from "lucide-react";
import { type DragEvent, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";

/** One file: dropped here, or chosen with the button. The server checks it again. */
export function Upload({ label, hint, accept, busy, working, onFile }: { label: string; hint: string; accept: string; busy: boolean; working: string; onFile: (file: File) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const take = (file?: File) => { if (file && !busy) onFile(file); };
  const drag = (on: boolean) => (e: DragEvent) => { e.preventDefault(); setOver(on); };
  return (
    <div onDragOver={drag(true)} onDragLeave={drag(false)} onDrop={(e) => { drag(false)(e); take(e.dataTransfer.files[0]); }}
      className={cn("flex flex-col items-center gap-2 rounded-xl border border-dashed border-input bg-card px-5 py-7 text-center transition-colors", over && "border-primary bg-muted")}>
      <span className="flex size-10 items-center justify-center rounded-lg bg-muted text-muted-foreground">{busy ? <Spinner /> : <UploadCloud className="size-5" aria-hidden />}</span>
      <p className="text-sm font-semibold">{busy ? working : label}</p>
      <p className="text-xs text-muted-foreground">{hint}</p>
      <Button type="button" variant="outline" disabled={busy} onClick={() => input.current?.click()}>Choose file</Button>
      <input ref={input} type="file" accept={accept} className="hidden" tabIndex={-1} onChange={(e) => { take(e.target.files?.[0]); e.target.value = ""; }} />
    </div>
  );
}
