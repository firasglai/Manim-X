import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const toneVariants = cva("", {
  variants: {
    tone: {
      neutral: "border-line text-subtle",
      ok: "border-ok/30 text-ok",
      warn: "border-warn/35 text-warn",
      danger: "border-danger/35 text-danger",
      info: "border-accent/35 text-accent-text",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export interface StatusCardProps extends Omit<React.HTMLAttributes<HTMLElement>, "title">, VariantProps<typeof toneVariants> {
  icon?: React.ReactNode;
  title: React.ReactNode;
  /** Right-aligned status text or badge. */
  trailing?: React.ReactNode;
  /** Buttons rendered under the body. */
  actions?: React.ReactNode;
}

/** Compact Linear-style notice: tinted icon tile, title, muted body, optional actions. */
export function StatusCard({ tone, icon, title, trailing, actions, className, children, ...props }: StatusCardProps) {
  return (
    <section className={cn("rounded-lg border border-solid border-line bg-surface px-3 py-2.5 text-foreground", className)} {...props}>
      <div className="flex items-center gap-2.5">
        {icon && <span className={cn("grid size-6 shrink-0 place-items-center rounded-md border border-solid bg-surface-2", toneVariants({ tone }))}>{icon}</span>}
        <h3 className="m-0 min-w-0 flex-1 [overflow-wrap:anywhere] text-[13px] font-medium leading-5">{title}</h3>
        {trailing && <div className="shrink-0 text-[11px] text-muted">{trailing}</div>}
      </div>
      {children && <div className={cn("grid gap-2 text-[12px] leading-[1.55] text-muted [&_p]:m-0", icon && "pl-[34px]", "mt-1.5")}>{children}</div>}
      {actions && <div className={cn("mt-2.5 flex flex-wrap items-center gap-2", icon && "pl-[34px]")}>{actions}</div>}
    </section>
  );
}
