import * as React from "react";
import { ChevronDown, ChevronsUpDown, Folder, SendHorizontal } from "lucide-react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@ui-sdk/react/select";
import { Popover, PopoverContent, PopoverTrigger } from "@ui-sdk/react/popover";
import { SegmentedControl, SegmentedControlIndicator, SegmentedControlItem } from "@ui-sdk/react/segmented-control";
import { Textarea } from "@ui-sdk/react/textarea";
import { Toggle } from "@ui-sdk/react/toggle";
import { RadioGroup, RadioItem } from "@/components/ui/radio-group";
import { Tooltip, TooltipContent, TooltipTrigger } from "@ui-sdk/react/tooltip";
import { cn } from "@/lib/utils";
import { useSurface } from "@/theme/surface";

const pillBase =
  "inline-flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border-0 bg-transparent px-2 text-[12px] font-normal leading-none text-muted transition-colors hover:bg-foreground/[0.06] hover:text-foreground disabled:pointer-events-none disabled:opacity-40";
const pillActive = "data-[open]:bg-foreground/[0.06] data-[open]:text-foreground";

export function Composer({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "@container/composer relative mx-auto w-full max-w-[760px] shrink-0 rounded-[18px] border border-solid border-input-line bg-surface-2 text-foreground focus-within:border-focus",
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
        "block max-h-[220px] min-h-[48px] w-full resize-none rounded-none border-0 bg-transparent px-4 pb-1 pt-3.5 text-[13px] leading-[1.55] text-foreground shadow-none outline-none",
        "placeholder:text-muted focus:border-0 focus:shadow-none focus:outline-none focus-visible:shadow-none focus-visible:outline-none",
        className,
      )}
      {...props}
    />
  );
}

export function ComposerToolbar({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex items-center justify-between gap-2 px-2.5 pb-2.5 pt-1", className)} {...props} />;
}

/** Select styled as a toolbar pill; the popup opens upward from the composer. */
export function ComposerSelect<T extends string>({ items, value, onValueChange, label, icon, display, side = "top", align = "start", triggerClassName }: {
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
}) {
  const surface = useSurface();
  return (
    <Select items={items} value={value} onValueChange={(next) => { if (next) onValueChange(next as T); }}>
      <SelectTrigger aria-label={label} className={cn(pillBase, pillActive, "w-auto min-w-0 justify-start [&::after]:hidden", triggerClassName)}>
        {icon}
        {display ?? <SelectValue />}
        <ChevronDown size={12} aria-hidden className="shrink-0 opacity-70" />
      </SelectTrigger>
      <SelectContent data-surface={surface} side={side} align={align} sideOffset={8} className="evs-portal min-w-40 rounded-xl border border-solid border-line bg-surface p-1 text-[12px] text-foreground shadow-xl">
        {items.map((item) => <SelectItem key={item.value} value={item.value} className="cursor-pointer rounded-md px-2 py-1.5 data-[highlighted]:bg-foreground/[0.07] data-[selected]:font-semibold">{item.label}</SelectItem>)}
      </SelectContent>
    </Select>
  );
}

/** Panel opened from the input row. The trigger is a round icon button, or a pill when `display` is given. */
export function ComposerPopover({ open, onOpenChange, label, title, icon, display, align = "start", className, children }: {
  open: boolean; onOpenChange: (open: boolean) => void; label: string; title?: string; icon?: React.ReactNode; display?: React.ReactNode; align?: "start" | "end"; className?: string; children: React.ReactNode;
}) {
  const surface = useSurface();
  return (
    <Popover open={open} onOpenChange={(next) => onOpenChange(next)}>
      <PopoverTrigger aria-label={label} title={title} className={cn(pillBase, pillActive, display ? "min-w-0 shrink" : "w-8 justify-center rounded-full border border-solid border-line px-0")}>
        {icon}{display}{display && <ChevronsUpDown size={12} aria-hidden className="shrink-0 opacity-70" />}
      </PopoverTrigger>
      <PopoverContent data-surface={surface} aria-label={label} side="top" align={align} sideOffset={10} collisionPadding={12} className={cn("evs-portal grid max-h-[min(var(--available-height),480px)] w-[340px] max-w-[calc(100vw-48px)] gap-3.5 overflow-y-auto rounded-xl border border-solid border-line bg-surface p-3 text-[12px] text-foreground shadow-xl", className)}>
        {children}
      </PopoverContent>
    </Popover>
  );
}

const optionRow = "flex w-full cursor-pointer items-center gap-2.5 rounded-lg border-0 bg-transparent px-2 py-1.5 text-left text-foreground transition-colors hover:bg-foreground/[0.06] disabled:cursor-not-allowed disabled:opacity-60";
const optionText = (label: string, hint: string, hintId: string) => (
  <span aria-hidden className="grid min-w-0 flex-1 gap-0.5"><span className="text-[13px] font-medium">{label}</span><span id={hintId} className="text-[11px] leading-[1.4] text-muted">{hint}</span></span>
);

/** An attachment or action row in the + panel. */
export function OptionAction({ label, hint, icon, disabled, onClick }: { label: string; hint: string; icon: React.ReactNode; disabled?: boolean; onClick: () => void }) {
  const hintId = React.useId();
  return <button type="button" aria-label={label} aria-describedby={hintId} disabled={disabled} onClick={onClick} className={optionRow}><span className="shrink-0 text-muted">{icon}</span>{optionText(label, hint, hintId)}</button>;
}

/** An on/off row in the + panel, drawn as a switch. */
export function OptionToggle({ label, name, hint, icon, pressed, onPressedChange }: { label: string; name: string; hint: string; icon: React.ReactNode; pressed: boolean; onPressedChange: (pressed: boolean) => void }) {
  const hintId = React.useId();
  return <Toggle aria-label={name} aria-describedby={hintId} pressed={pressed} onPressedChange={onPressedChange} className={cn(optionRow, "group h-auto justify-start")}>
    <span className="shrink-0 text-muted">{icon}</span>{optionText(label, hint, hintId)}
    <span aria-hidden className={cn("flex h-4 w-7 shrink-0 items-center rounded-full p-0.5 transition-colors", pressed ? "justify-end bg-accent" : "bg-line-strong")}><span className="size-3 rounded-full bg-white" /></span>
  </Toggle>;
}

/** One choice per row, for lists too long for a segmented control. */
export function OptionList<T extends string>({ value, onValueChange, options, label }: {
  value: T; onValueChange: (value: T) => void; label: string; options: Array<{ value: T; label: string }>;
}) {
  return <RadioGroup aria-label={label} value={value} onValueChange={(next) => onValueChange(next as T)} className="gap-1">
    {options.map((option) => <RadioItem key={option.value} value={option.value} aria-label={option.label} className="py-1.5 text-[12px]">{option.label}</RadioItem>)}
  </RadioGroup>;
}

/** Label-on-top field for the options popover. */
export function OptionField({ label, className, children }: { label: string; className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("grid min-w-0 content-start gap-1.5", className)}>
      <span className="text-[11px] font-medium text-muted">{label}</span>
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
        <SegmentedControlItem key={option.value} value={option.value} className="h-7 cursor-pointer rounded-md border-0 bg-transparent px-2.5 text-[12px] font-medium text-muted data-[checked]:text-foreground">{option.label}</SegmentedControlItem>
      ))}
    </SegmentedControl>
  );
}

export const ComposerIconButton = React.forwardRef<HTMLButtonElement, React.ButtonHTMLAttributes<HTMLButtonElement>>(({ className, type, ...props }, ref) => (
  <button
    ref={ref}
    type={type ?? "button"}
    className={cn("grid size-6 shrink-0 cursor-pointer place-items-center rounded-full border-0 bg-transparent text-muted transition-colors hover:bg-foreground/[0.06] hover:text-foreground disabled:pointer-events-none disabled:opacity-40", className)}
    {...props}
  />
));
ComposerIconButton.displayName = "ComposerIconButton";

/** Icon button named and described by a ui-sdk Tooltip. */
export function ComposerTooltipButton({ tip, className, children, ...props }: Omit<React.ComponentProps<typeof TooltipTrigger>, "children"> & { tip: string; children: React.ReactNode }) {
  const surface = useSurface();
  return (
    <Tooltip>
      <TooltipTrigger type="button" className={cn("grid size-6 shrink-0 cursor-pointer place-items-center rounded-full border-0 bg-transparent p-0 text-muted transition-colors hover:bg-foreground/[0.06] hover:text-foreground disabled:pointer-events-none disabled:opacity-40", className)} {...props}>{children}</TooltipTrigger>
      <TooltipContent data-surface={surface} className="evs-portal rounded-md border border-solid border-line-strong bg-surface px-2 py-1 text-[11px] text-foreground shadow-lg">{tip}</TooltipContent>
    </Tooltip>
  );
}

/** A pill with a visible "Send", or a round icon button when the input is narrow. The accessible name never changes. */
export const ComposerSendButton = React.forwardRef<HTMLButtonElement, React.ButtonHTMLAttributes<HTMLButtonElement>>(({ className, type, ...props }, ref) => (
  <button
    ref={ref}
    type={type ?? "button"}
    className={cn(
      "inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center gap-2 rounded-full border-0 bg-accent p-0 text-[13px] font-medium leading-none text-accent-fg transition-colors",
      "hover:brightness-110 disabled:cursor-not-allowed disabled:bg-send-idle disabled:text-send-idle-fg disabled:opacity-100 @[440px]/composer:w-auto @[440px]/composer:px-4",
      className,
    )}
    {...props}
  >
    <span className="hidden @[440px]/composer:inline">Send</span>
    <SendHorizontal size={14} aria-hidden />
  </button>
));
ComposerSendButton.displayName = "ComposerSendButton";

/** Attachment / reference chip shown above the textarea. */
export function ComposerChip({ icon, onRemove, removeLabel, className, children, ...props }: Omit<React.HTMLAttributes<HTMLSpanElement>, "children"> & {
  icon?: React.ReactNode; onRemove?: () => void; removeLabel?: string; children: React.ReactNode;
}) {
  return (
    <span className={cn("inline-flex h-6 max-w-full items-center gap-1.5 rounded-md border border-solid border-line-strong bg-surface px-2 text-[11px] text-foreground", className)} {...props}>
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
    <div className="mx-auto flex w-full max-w-[760px] min-w-0 items-center gap-1.5 px-4 pb-2 pt-1.5 text-[11px] text-muted" data-slot-footer>
      <Folder size={11} aria-hidden className="shrink-0" />
      <span className="min-w-0 truncate" title={path}>{path}</span>
    </div>
  );
}
