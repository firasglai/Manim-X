import { useState } from "react";
import type { AskRequest } from "../hooks/useAsk";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./ui/dialog";

interface Props { request: AskRequest; onSettle: (value: string | null) => void; }

export function AskDialog({ request, onSettle }: Props) {
  const [value, setValue] = useState(request.initialValue ?? "");
  const asksText = request.label !== undefined;
  return <Dialog open onOpenChange={(next) => { if (!next) onSettle(null); }}>
    <DialogContent className="confirm-modal">
      <header><DialogTitle asChild><strong>{request.title}</strong></DialogTitle></header>
      <DialogDescription asChild><p>{request.message}</p></DialogDescription>
      <form onSubmit={(event) => { event.preventDefault(); if (!asksText || value.trim()) onSettle(value); }}>
        {asksText && <label className="confirm-modal-field">
          <span>{request.label}</span>
          <input autoFocus maxLength={120} value={value} onChange={(event) => setValue(event.target.value)} onFocus={(event) => event.target.select()}/>
        </label>}
        <footer className="confirm-modal-actions">
          <button type="button" onClick={() => onSettle(null)}>{request.cancelLabel ?? "Cancel"}</button>
          <button type="submit" className={request.danger ? "danger-button" : undefined} disabled={asksText && !value.trim()}>{request.confirmLabel}</button>
        </footer>
      </form>
    </DialogContent>
  </Dialog>;
}
