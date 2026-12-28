import * as React from "react";
import * as RadioGroupPrimitive from "@radix-ui/react-radio-group";
import { cn } from "@/lib/utils";

export const RadioGroup = React.forwardRef<
  React.ComponentRef<typeof RadioGroupPrimitive.Root>,
  React.ComponentPropsWithoutRef<typeof RadioGroupPrimitive.Root>
>(({ className, ...props }, ref) => <RadioGroupPrimitive.Root ref={ref} className={cn("grid gap-1.5", className)} {...props} />);
RadioGroup.displayName = "RadioGroup";

/** A bordered row that acts as a radio: arrow keys move selection, Space selects. */
export const RadioItem = React.forwardRef<
  React.ComponentRef<typeof RadioGroupPrimitive.Item>,
  React.ComponentPropsWithoutRef<typeof RadioGroupPrimitive.Item>
>(({ className, children, ...props }, ref) => (
  <RadioGroupPrimitive.Item
    ref={ref}
    className={cn(
      "group flex w-full cursor-pointer items-center gap-2.5 rounded-md border border-solid border-line bg-transparent px-2.5 py-2 text-left text-foreground transition-colors",
      "hover:border-line-strong hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-40",
      "data-[state=checked]:border-accent-text/60 data-[state=checked]:bg-accent-soft",
      className,
    )}
    {...props}
  >
    <span
      aria-hidden
      className="grid size-3.5 shrink-0 place-items-center rounded-full border border-solid border-line-strong group-data-[state=checked]:border-accent-text"
    >
      <RadioGroupPrimitive.Indicator className="size-1.5 rounded-full bg-accent-text" />
    </span>
    {children}
  </RadioGroupPrimitive.Item>
));
RadioItem.displayName = "RadioItem";
