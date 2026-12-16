import { useState } from "react";
import { Clock, KeyRound, Loader2, Lock, RefreshCw } from "lucide-react";
import type { LicenseResult } from "../hooks/useLicense";
import { LICENSE_WARNING_DAYS, type LicenseStatus } from "../types/license";

/**
 * Shown instead of the studio when the host refuses to work. It is a screen,
 * not the enforcement: the gate is `license::require_licensed` in the compiled
 * host, which every command passes through. Removing this component would make
 * the application look available and still do nothing.
 */
export function LicenseGate({ status, error, busy, refresh, activate }: LicenseResult) {
  const [token, setToken] = useState("");
  const reason = status?.state === "locked"
    ? status.reason
    : "The licence could not be read.";

  return <main className="licence-gate" role="main">
    <div className="licence-card">
      <div className="licence-icon" aria-hidden="true"><Lock size={22} /></div>
      <h1>Licence required</h1>
      <p className="licence-reason">{reason}</p>

      {status?.customer && <dl className="licence-facts">
        <div><dt>Licensed to</dt><dd>{status.customer}</dd></div>
        {status.licenseId && <div><dt>Licence</dt><dd>{status.licenseId}</dd></div>}
        {status.validUntil && <div><dt>Valid until</dt><dd>{formatDate(status.validUntil)}</dd></div>}
      </dl>}

      <p className="licence-help">
        If a renewal has been issued, check for it now. Otherwise contact your supplier.
      </p>

      <div className="licence-actions">
        <button type="button" className="licence-primary" disabled={busy} onClick={() => void refresh()}>
          {busy ? <Loader2 size={15} className="is-spinning" /> : <RefreshCw size={15} />}
          {busy ? "Checking…" : "Check for a renewal"}
        </button>
      </div>

      <details className="licence-manual">
        <summary><KeyRound size={14} /> Enter a licence by hand</summary>
        <p>For a machine with no internet connection. Paste the licence supplied to you.</p>
        <textarea
          value={token}
          spellCheck={false}
          rows={4}
          placeholder="Paste the licence here"
          aria-label="Licence"
          onChange={(event) => setToken(event.target.value)}
        />
        <button type="button" disabled={busy || token.trim().length === 0} onClick={() => void activate(token)}>
          Install licence
        </button>
      </details>

      {error && <p className="licence-error" role="alert">{error}</p>}
    </div>
  </main>;
}

/**
 * The in-shell warning. Returns null unless expiry is close or the licence is
 * already running on offline grace, so a healthy install shows nothing.
 */
export function LicenseBanner({ status }: { status: LicenseStatus | null }) {
  if (status === null || status.state === "locked") return null;
  if (status.state === "licensed" && status.daysLeft > LICENSE_WARNING_DAYS) return null;

  const grace = status.state === "grace";
  const days = Math.max(0, status.daysLeft);
  const plural = days === 1 ? "day" : "days";

  return <div className={`licence-banner${grace ? " licence-banner-urgent" : ""}`} role="status" aria-live="polite">
    <Clock size={15} />
    <span>
      {grace
        ? `This licence expired on ${formatDate(status.validUntil)}. It will stop working in ${days} ${plural}.`
        : days === 0
          ? "This licence expires today."
          : `This licence expires in ${days} ${plural}.`}
    </span>
  </div>;
}

function formatDate(value: string | null): string {
  if (!value) return "an unknown date";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
}
