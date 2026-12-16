/**
 * What the host reports about the installed licence. Deliberately thin: the
 * refresh endpoint, the stored token, the key and every path stay in Rust.
 * Mirrors `license::LicenseStatus`, which is `#[serde(flatten)]`-ed over the
 * verdict, so `state` and its fields sit alongside the descriptive ones.
 */
export type LicenseStatus =
  | {
      state: "licensed";
      /** Whole days until expiry. 7 or fewer shows the renewal warning. */
      daysLeft: number;
      customer: string | null;
      licenseId: string | null;
      validUntil: string | null;
    }
  | {
      state: "grace";
      /** Whole days of offline grace left before the lock. */
      daysLeft: number;
      customer: string | null;
      licenseId: string | null;
      validUntil: string | null;
    }
  | {
      state: "locked";
      /** Shown verbatim on the lock screen. Written by the host, for a person. */
      reason: string;
      customer: string | null;
      licenseId: string | null;
      validUntil: string | null;
    };

/** Whether the application is allowed to do any work at all. */
export function licenseRuns(status: LicenseStatus | null): boolean {
  return status !== null && status.state !== "locked";
}

/** The renewal warning threshold, in days. */
export const LICENSE_WARNING_DAYS = 7;
