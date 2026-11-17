import { ArrowUpCircle, X } from "lucide-react";
import type { AppUpdateResult } from "../hooks/useAppUpdate";

export function UpdateBanner({ state, version, percentage, error, install, dismiss }: AppUpdateResult) {
  if (state === "idle" || state === "checking") return null;

  const downloading = state === "downloading" || state === "ready";
  return <div className="update-banner" role="status" aria-live="polite">
    <ArrowUpCircle size={15} />
    <span className="update-banner-text">
      {state === "error"
        ? `Update failed: ${error}`
        : downloading
          ? `Downloading ${version}${percentage === null ? "…" : ` — ${percentage}%`}${state === "ready" ? " · restarting" : ""}`
          : `Version ${version} is available.`}
    </span>
    {!downloading && <button type="button" className="update-banner-install" onClick={() => void install()}>
      {state === "error" ? "Try again" : "Install and restart"}
    </button>}
    {!downloading && <button type="button" className="update-banner-dismiss" aria-label="Dismiss update notice" onClick={dismiss}>
      <X size={14} />
    </button>}
  </div>;
}
