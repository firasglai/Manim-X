import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const bubbleVariants = cva("min-w-0 text-[13px] leading-[1.55] text-foreground", {
  variants: {
    role: {
      // Linear-style: the user's message is a quiet raised bubble, the assistant speaks on the canvas.
      user: "ml-auto w-fit max-w-[88%] rounded-xl rounded-br-sm border border-solid border-line-strong bg-surface-2 px-3 py-2",
      assistant: "mr-auto w-full max-w-full px-0.5",
    },
  },
  defaultVariants: { role: "assistant" },
});

export interface ChatMessageProps extends Omit<React.HTMLAttributes<HTMLElement>, "role">, VariantProps<typeof bubbleVariants> {
  /** Small caption above the body, e.g. "You" or an interview topic. */
  label?: React.ReactNode;
  /** Chips rendered under the body (model, scene reference, pinned frames…). */
  meta?: React.ReactNode;
}

export function ChatMessage({ role, label, meta, className, children, ...props }: ChatMessageProps) {
  return (
    <article className={cn("flex", role === "user" && "justify-end")} {...props}>
      <div className={cn(bubbleVariants({ role }), className)}>
        {label && <div className="mb-1 text-[10px] font-medium uppercase tracking-[0.06em] text-subtle">{label}</div>}
        <div className="grid gap-2 [&_p]:m-0">{children}</div>
        {meta && <div className="mt-2 flex flex-wrap items-center gap-1.5">{meta}</div>}
      </div>
    </article>
  );
}
