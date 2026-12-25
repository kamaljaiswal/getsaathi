import Link from "next/link";
import { Row, Tone } from "@/components/page";
import { Button } from "@/components/ui/button";
import { api, type Repair, rupees } from "@/lib/api";
import type { Page } from "@/lib/usePage";
import { cn } from "@/lib/utils";

const STEPS = ["Reported", "With vendor", "Fixed"];

/** One repair: how far it is, and what a manager may do about it. `here`: we are already on its thing's page. */
export function RepairCard({ x, on, here = false }: { x: Repair; on: Page; here?: boolean }) {
  const cost = x.amount === undefined ? null : x.amount === null ? "Cost not known" : x.amount === 0 ? "Paid nothing" : rupees(x.amount);
  return (
    <Row>
      <div className="flex min-w-0 flex-1 basis-80 flex-col gap-1.5 break-words">
        <b>{here ? x.problem[0].toUpperCase() + x.problem.slice(1) : <><Link href={`/asset?id=${x.asset}`} className="text-primary hover:underline">{x.name}</Link>: {x.problem}</>}</b>
        <p className="text-sm text-muted-foreground">{x.text}</p>
        {x.done ? cost && <div className="flex gap-2"><Tone tone="grey">{cost}</Tone>{x.though_covered && <Tone tone="warn">Charged though covered</Tone>}</div> : (
          <ol className="mt-1 flex max-w-md gap-1.5 text-xs text-muted-foreground" aria-label="Progress">
            {STEPS.map((s, i) => <li key={s} className={cn("flex-1 border-t-4 pt-1", i < x.step && "border-primary font-semibold text-foreground")} aria-current={i + 1 === x.step ? "step" : undefined}>{s}</li>)}
          </ol>
        )}
      </div>
      {(x.remind || x.close) && <div className="flex flex-wrap gap-2">
        {x.remind && <Button disabled={on.waiting} onClick={() => on.act(() => api.begin("remind", x.id))}>{x.remind}</Button>}
        {x.close && <Button variant={x.remind ? "outline" : "default"} disabled={on.waiting} aria-label={`It works, close it: ${x.name}, ${x.problem}`} onClick={() => on.act(() => api.begin("close", x.id))}>It works, close it</Button>}
      </div>}
    </Row>
  );
}
