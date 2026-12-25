import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { cn } from "@/lib/utils";

/** The pieces every page is made of. */
const TONES = { good: "success", warn: "warning", bad: "danger", grey: "secondary" } as const;

export function Tone({ tone, children }: { tone: string; children: ReactNode }) {
  return <Badge variant={TONES[tone as keyof typeof TONES] ?? "secondary"}>{children}</Badge>;
}

export function PageHead({ title, sub, children, action }: { title: ReactNode; sub?: ReactNode; children?: ReactNode; action?: ReactNode }) {
  return (
    <header className="flex flex-col gap-1">
      {children}
      <div className="flex flex-wrap items-center justify-between gap-3"><h1 className="text-3xl font-bold">{title}</h1>{action}</div>
      {sub && <p className="text-muted-foreground">{sub}</p>}
    </header>
  );
}

export function Section({ title, sub, action, className, children }: { title: ReactNode; sub?: ReactNode; action?: ReactNode; className?: string; children: ReactNode }) {
  return (
    <section className={cn("flex min-w-0 flex-col gap-3", className)}>
      <div className="flex min-h-10 flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">{title}</h2>{action}</div>
      {sub && <p className="text-muted-foreground">{sub}</p>}
      {children}
    </section>
  );
}

/** A card of lines, one under another. */
export function Rows({ className, children }: { className?: string; children: ReactNode }) {
  return <Card className={cn("gap-0 divide-y py-0 text-[15px] shadow-xs", className)}>{children}</Card>;
}

export function Row({ small, className, children }: { small?: boolean; className?: string; children: ReactNode }) {
  return <div className={cn("flex flex-wrap items-center justify-between gap-x-5 gap-y-3 px-5 py-4", small && "py-3 text-sm", className)}>{children}</div>;
}

export function Nothing({ title, text }: { title?: string; text?: string }) {
  return <Empty className="py-8"><EmptyHeader>{title && <EmptyTitle>{title}</EmptyTitle>}{text && <EmptyDescription>{text}</EmptyDescription>}</EmptyHeader></Empty>;
}
