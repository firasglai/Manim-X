import * as React from "react";
import { ArrowUp, ChevronDown, Folder } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@ui-sdk/react/select";
import { Popover, PopoverContent, PopoverTrigger } from "@ui-sdk/react/popover";
import { SegmentedControl, SegmentedControlIndicator, SegmentedControlItem } from "@ui-sdk/react/segmented-control";
import { Textarea } from "@ui-sdk/react/textarea";
import { Toggle } from "@ui-sdk/react/toggle";
import { Tooltip, TooltipContent, TooltipTrigger } from "@ui-sdk/react/tooltip";
import { cn } from "@/lib/utils";

const pillBase =
  "inline-flex h-6 shrink-0 cursor-pointer items-center gap-1 rounded-md border-0 bg-transparent px-1.5 text-[10px] font-normal leading-none text-[#9aa1c4] transition-colors hover:bg-white/[0.06] hover:text-white disabled:pointer-events-none disabled:opacity-40";
const pillActive = "data-[pressed]:bg-white/10 data-[pressed]:text-white data-[open]:bg-white/[0.06] data-[open]:text-white";

export function Composer({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "@container/composer relative mx-3 mb-1 mt-1 shrink-0 rounded-2xl border border-solid border-[#363a4d] bg-[#272a39] text-[#b9c2ee]",
        className,
      )}
      {...props}
    />
  );
}

/** ui-sdk Textarea that grows with its text (autoResize); Enter sends, Shift+Enter adds a line. */
export function ComposerTextarea({
  className, onSubmit, onKeyDown, onChange, ...props
}: Omit<React.ComponentProps<typeof Textarea>, "rows" | "onSubmit"> & { onSubmit?: () => void }) {
  return (
    <Textarea
      autoResize
      rows={1}
      onChange={onChange}
      onKeyDown={(event) => {
        onKeyDown?.(event);
        if (event.defaultPrevented || !onSubmit) return;
        if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
          event.preventDefault();
          onSubmit();
        }
      }}
      className={cn(
        "block max-h-[220px] min-h-[40px] w-full resize-none rounded-none border-0 bg-transparent px-3 pb-0.5 pt-3 text-[12px] leading-[1.5] text-[#b9c2ee] shadow-none outline-none",
        "placeholder:text-[#7d86ad] focus:border-0 focus:shadow-none focus:outline-none focus-visible:shadow-none focus-visible:outline-none",
        className,
      )}
      {...props}
    />
  );
}

export function ComposerToolbar({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex items-center justify-between gap-0.5 px-2 pb-1.5 pt-0 @[400px]/composer:gap-1 @[400px]/composer:px-2.5 @[400px]/composer:pb-2", className)} {...props} />;
}

/** Pill-shaped ui-sdk Toggle (plan mode). */
export function ComposerToggle({ className, ...props }: React.ComponentProps<typeof Toggle>) {
  return <Toggle className={cn(pillBase, pillActive, className)} {...props} />;
}

/** Pill-shaped plain button (pin frame). */
export const ComposerPill = React.forwardRef<HTMLButtonElement, React.ButtonHTMLAttributes<HTMLButtonElement>>(({ className, type, ...props }, ref) => (
  <button ref={ref} type={type ?? "button"} className={cn(pillBase, className)} {...props} />
));
ComposerPill.displayName = "ComposerPill";

/** Select styled as a toolbar pill; the popup opens upward from the composer. */
export function ComposerSelect<T extends string>({ items, value, onValueChange, label, icon, display, side = "top", align = "start", triggerClassName, contentClassName }: {
  items: Array<{ value: T; label: string }>;
  value: T;
  onValueChange: (value: T) => void;
  /** Accessible name of the trigger, e.g. "Model: GPT-6.1 Sol". */
  label: string;
  icon?: React.ReactNode;
  display?: React.ReactNode;
  side?: "top" | "bottom";
  align?: "start" | "end";
  triggerClassName?: string;
  contentClassName?: string;
}) {
  return (
    <Select items={items} value={value} onValueChange={(next) => { if (next) onValueChange(next as T); }}>
      <SelectTrigger aria-label={label} className={cn(pillBase, pillActive, "w-auto min-w-0 justify-start [&::after]:hidden", triggerClassName)}>
        {icon}
        {display ?? <SelectValue />}
        <ChevronDown size={10} aria-hidden className="hidden opacity-60 @[400px]/composer:block" />
      </SelectTrigger>
      <SelectContent side={side} align={align} sideOffset={8} className={cn("min-w-40 rounded-xl border border-solid border-[#363a4d] bg-[#202330] p-0.5 text-[10px] shadow-xl", contentClassName)}>
        {items.map((item) => <SelectItem key={item.value} value={item.value} className="cursor-pointer rounded-md px-2 py-1 data-[highlighted]:bg-white/[0.07] data-[selected]:text-white">{item.label}</SelectItem>)}
      </SelectContent>
    </Select>
  );
}

/** Popover that opens above the composer toolbar; the trigger is an icon pill. */
export function ComposerPopover({ open, onOpenChange, label, title, icon, text, align = "start", children }: {
  open: boolean; onOpenChange: (open: boolean) => void; label: string; title?: string; icon: React.ReactNode; text?: string; align?: "start" | "end"; children: React.ReactNode;
}) {
  return (
    <Popover open={open} onOpenChange={(next) => onOpenChange(next)}>
      <PopoverTrigger aria-label={label} title={title} className={cn(pillBase, pillActive, text ? "gap-1.5" : "w-6 justify-center px-0")}>{icon}{text && <><span className="hidden @[460px]/composer:inline">{text}</span><ChevronDown size={10} aria-hidden className="hidden opacity-60 @[460px]/composer:block" /></>}</PopoverTrigger>
      <PopoverContent side="top" align={align} sideOffset={10} className="grid w-[300px] max-w-[calc(100vw-48px)] gap-3 rounded-xl border border-solid border-[#363a4d] bg-[#202330] p-3 text-[10px] text-foreground shadow-xl">
        {children}
      </PopoverContent>
    </Popover>
  );
}

/** Label-on-top field for the options popover. */
export function OptionField({ label, className, children }: { label: string; className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("grid min-w-0 content-start gap-1.5", className)}>
      <span className="text-[8px] font-medium uppercase tracking-[0.06em] text-subtle">{label}</span>
      {children}
    </div>
  );
}

/** ui-sdk SegmentedControl (radio semantics, sliding indicator). */
export function OptionSegments<T extends string>({ value, onValueChange, options, label }: {
  value: T; onValueChange: (value: T) => void; label: string; options: Array<{ value: T; label: string }>;
}) {
  return (
    <SegmentedControl aria-label={label} value={value} onValueChange={(next) => { if (next) onValueChange(next as T); }} className="w-fit max-w-full flex-wrap rounded-lg border border-solid border-line bg-background/50 p-0.5">
      <SegmentedControlIndicator className="rounded-md bg-surface-2 shadow-[0_0_0_1px_var(--evs-line-strong)]" />
      {options.map((option) => (
        <SegmentedControlItem key={option.value} value={option.value} className="h-5 cursor-pointer rounded-md border-0 bg-transparent px-1.5 text-[10px] font-medium text-muted data-[checked]:text-foreground">{option.label}</SegmentedControlItem>
      ))}
    </SegmentedControl>
  );
}

export const ComposerIconButton = React.forwardRef<HTMLButtonElement, React.ButtonHTMLAttributes<HTMLButtonElement>>(({ className, type, ...props }, ref) => (
  <button
    ref={ref}
    type={type ?? "button"}
    className={cn("grid size-6 shrink-0 cursor-pointer place-items-center rounded-full border-0 bg-transparent text-[#9aa1c4] transition-colors hover:bg-white/[0.06] hover:text-white disabled:pointer-events-none disabled:opacity-40", className)}
    {...props}
  />
));
ComposerIconButton.displayName = "ComposerIconButton";

/** Icon button named and described by a ui-sdk Tooltip. */
export function ComposerTooltipButton({ tip, className, children, ...props }: Omit<React.ComponentProps<typeof TooltipTrigger>, "children"> & { tip: string; children: React.ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger type="button" className={cn("grid size-6 shrink-0 cursor-pointer place-items-center rounded-full border-0 bg-transparent p-0 text-[#9aa1c4] transition-colors hover:bg-white/[0.06] hover:text-white disabled:pointer-events-none disabled:opacity-40", className)} {...props}>{children}</TooltipTrigger>
      <TooltipContent className="rounded-md border border-solid border-line-strong bg-surface px-2 py-1 text-[11px] text-foreground shadow-lg">{tip}</TooltipContent>
    </Tooltip>
  );
}

export const ComposerSendButton = React.forwardRef<HTMLButtonElement, React.ButtonHTMLAttributes<HTMLButtonElement>>(({ className, type, children, ...props }, ref) => (
  <button
    ref={ref}
    type={type ?? "button"}
    className={cn(
      "grid size-6 shrink-0 cursor-pointer place-items-center rounded-full border-0 bg-[#5766a3] text-white transition-colors",
      "hover:bg-[#6577bb] disabled:cursor-not-allowed disabled:bg-[#3a4060] disabled:text-[#8a92b8] disabled:opacity-100",
      className,
    )}
    {...props}
  >
    {children ?? <ArrowUp size={13} strokeWidth={2.2} aria-hidden />}
  </button>
));
ComposerSendButton.displayName = "ComposerSendButton";

/** Attachment / reference chip shown above the textarea. */
export function ComposerChip({ icon, onRemove, removeLabel, className, children, ...props }: Omit<React.HTMLAttributes<HTMLSpanElement>, "children"> & {
  icon?: React.ReactNode; onRemove?: () => void; removeLabel?: string; children: React.ReactNode;
}) {
  return (
    <span className={cn("inline-flex h-5 max-w-full items-center gap-1 rounded-md border border-solid border-line-strong bg-surface-2 px-1.5 text-[10px] text-foreground", className)} {...props}>
      {icon && <span className="shrink-0 text-muted">{icon}</span>}
      <span className="min-w-0 truncate">{children}</span>
      {onRemove && (
        <button type="button" aria-label={removeLabel} onClick={onRemove} className="grid size-4 shrink-0 cursor-pointer place-items-center rounded border-0 bg-transparent p-0 text-subtle hover:bg-line hover:text-foreground">
          <span aria-hidden className="text-[13px] leading-none">×</span>
        </button>
      )}
    </span>
  );
}

/** Muted line under the composer, e.g. the project folder. */
export function ComposerFooter({ path }: { path: string }) {
  return (
    <div className="mx-4 mb-2 flex min-w-0 items-center gap-1.5 text-[10px] text-[#7d8196]" data-slot-footer>
      <Folder size={11} aria-hidden className="shrink-0" />
      <span className="min-w-0 truncate" title={path}>{path}</span>
    </div>
  );
}
