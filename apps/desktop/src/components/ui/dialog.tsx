import * as React from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { cn } from "@/lib/utils";
import { useSurface } from "@/theme/surface";

export const Dialog = DialogPrimitive.Root;
export const DialogTitle = DialogPrimitive.Title;
export const DialogDescription = DialogPrimitive.Description;
export const DialogClose = DialogPrimitive.Close;

type ContentProps = React.ComponentPropsWithoutRef<typeof DialogPrimitive.Content>;
type ContentRef = React.ComponentRef<typeof DialogPrimitive.Content>;

// A menu closes as its item opens a dialog, taking the focused item with it. The control focused before
// the menu is its button, which is where focus belongs afterwards.
let lastFocused: Element | null = null;
document.addEventListener("focusin", ({ target }) => {
  if (target instanceof Element && !target.closest("[role=menu]")) lastFocused = target;
});

function findOpener(): Element | null {
  const focused = document.activeElement;
  return focused && focused !== document.body && !focused.closest("[role=menu]") ? focused : lastFocused;
}

/**
 * Mounted only while the dialog is open, so the opener is read before anything inside takes focus. Radix
 * would remember an autoFocus field in the dialog itself, and focus would then be lost on close.
 */
const DialogBody = React.forwardRef<ContentRef, ContentProps>(({ className, onInteractOutside, ...props }, ref) => {
  const surface = useSurface();
  const [opener] = React.useState(findOpener);
  return <DialogPrimitive.Content
    ref={ref}
    data-surface={surface}
    className={cn("fixed left-1/2 top-1/2 z-[101] -translate-x-1/2 -translate-y-1/2 outline-none", className)}
    onCloseAutoFocus={(event) => {
      event.preventDefault();
      const usable = opener instanceof HTMLElement && opener.isConnected && !opener.matches(":disabled");
      (usable ? opener : document.querySelector<HTMLElement>("main"))?.focus();
    }}
    onInteractOutside={(event) => {
      // Messages and job progress sit above dialogs. Using them must not close the dialog.
      if ((event.target as Element | null)?.closest("[data-sonner-toaster], .export-panel")) event.preventDefault();
      onInteractOutside?.(event);
    }}
    {...props}
  />;
});
DialogBody.displayName = "DialogBody";

/** Overlay and centred content. The content supplies its own look. */
export const DialogContent = React.forwardRef<ContentRef, ContentProps>((props, ref) => <DialogPrimitive.Portal>
  <DialogPrimitive.Overlay className="evs-portal fixed inset-0 z-[100] bg-black/60" />
  <DialogBody ref={ref} {...props} />
</DialogPrimitive.Portal>);
DialogContent.displayName = "DialogContent";
