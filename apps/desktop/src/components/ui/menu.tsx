import * as React from "react";
import { Menu, MenuContent as MenuContentPrimitive, MenuItem as MenuItemPrimitive, MenuTrigger } from "@ui-sdk/react/menu";
import { cn } from "@/lib/utils";
import { useSurface } from "@/theme/surface";

export { Menu, MenuTrigger };

export function MenuContent({ className, ...props }: Omit<React.ComponentProps<typeof MenuContentPrimitive>, "className"> & { className?: string }) {
  const surface = useSurface();
  return <MenuContentPrimitive data-surface={surface} sideOffset={4} className={cn("evs-portal min-w-44 rounded-lg border border-solid border-line bg-surface p-1 text-[12px] text-foreground shadow-xl", className)} {...props} />;
}

export function MenuItem({ className, ...props }: Omit<React.ComponentProps<typeof MenuItemPrimitive>, "className"> & { className?: string }) {
  return <MenuItemPrimitive className={cn("flex h-8 cursor-pointer items-center gap-2 rounded-md px-2 data-[highlighted]:bg-foreground/[0.07]", className)} {...props} />;
}
