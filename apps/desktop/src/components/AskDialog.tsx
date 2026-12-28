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
        {asksText && <div className="confirm-modal-field"><label>
          <span>{request.label}</span>
          <input autoFocus maxLength={120} value={value} onChange={(event) => setValue(event.target.value)} onFocus={(event) => event.target.select()}/>
        </label></div>}
        <footer className="confirm-modal-actions">
          <button type="button" onClick={() => onSettle(null)}>{request.cancelLabel ?? "Cancel"}</button>
          {request.alternative && <button type="button" onClick={() => onSettle(request.alternative!.value)}>{request.alternative.label}</button>}
          <button type="submit" className={request.danger ? "danger-button" : undefined} disabled={asksText && !value.trim()}>{request.confirmLabel}</button>
        </footer>
      </form>
    </DialogContent>
  </Dialog>;
}
