import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-md border border-solid text-[12px] font-medium leading-none transition-colors cursor-pointer select-none disabled:pointer-events-none disabled:opacity-40",
  {
    variants: {
      variant: {
        default: "border-accent bg-accent text-accent-fg hover:brightness-110",
        outline: "border-line-strong bg-transparent text-foreground hover:bg-surface-2",
        secondary: "border-line bg-surface-2 text-foreground hover:border-line-strong hover:bg-surface-2/60",
        ghost: "border-transparent bg-transparent text-muted hover:bg-surface-2 hover:text-foreground",
      },
      size: { default: "h-7 px-2.5", sm: "h-6 px-2 text-[11px]", icon: "h-7 w-7 p-0" },
    },
    defaultVariants: { variant: "outline", size: "default" },
  },
);

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, asChild = false, type, ...props }, ref) => {
  const Comp = asChild ? Slot : "button";
  return <Comp ref={ref} type={asChild ? undefined : (type ?? "button")} className={cn(buttonVariants({ variant, size }), className)} {...props} />;
});
Button.displayName = "Button";
