import Link from "next/link";
import { api, type Repair, rupees } from "@/lib/api";
import type { Page } from "@/lib/usePage";

const STEPS = ["Reported", "With vendor", "Fixed"];

/** One repair: how far it is, and what a manager may do about it. `here`: we are already on its thing's page. */
export function RepairCard({ x, on, here = false }: { x: Repair; on: Page; here?: boolean }) {
  const cost = x.amount === undefined ? null : x.amount === null ? "Cost not known" : x.amount === 0 ? "Paid nothing" : rupees(x.amount);
  return (
    <div className="line">
      <div className="what">
        <b>{here ? x.problem[0].toUpperCase() + x.problem.slice(1) : <><Link href={`/asset?id=${x.asset}`}>{x.name}</Link>: {x.problem}</>}</b>
        <p className="soft">{x.text}</p>
        {x.done ? cost && <div className="row"><span className="tag grey">{cost}</span>{x.though_covered && <span className="tag warn">Charged though covered</span>}</div> : (
          <ol className="steps" aria-label="Progress">
            {STEPS.map((s, i) => <li key={s} className={i < x.step ? "on" : ""} aria-current={i + 1 === x.step ? "step" : undefined}>{s}</li>)}
          </ol>
        )}
      </div>
      {(x.remind || x.close) && <div className="row">
        {x.remind && <button className="main" disabled={on.waiting} onClick={() => on.act(() => api.begin("remind", x.id))}>{x.remind}</button>}
        {x.close && <button className={x.remind ? "" : "main"} disabled={on.waiting} aria-label={`It works, close it: ${x.name}, ${x.problem}`} onClick={() => on.act(() => api.begin("close", x.id))}>It works, close it</button>}
      </div>}
    </div>
  );
}
