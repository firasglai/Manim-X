/**
 * Read-only platform detection, for wording and keyboard shortcuts only.
 *
 * Nothing here is ever sent to Rust: the host knows its own platform and owns every
 * decision that depends on it. The frontend reads the user agent purely to say "⌘" on a
 * Mac and to name Metal rather than a graphics driver.
 */

type NavigatorLike = { userAgent?: string; platform?: string };

export function isMacPlatform(nav: NavigatorLike | undefined = globalThis.navigator): boolean {
  if (!nav) return false;
  return /mac/i.test(nav.platform ?? "") || /Macintosh|Mac OS X/.test(nav.userAgent ?? "");
}

/** `⌘B` on a Mac, `Ctrl+B` elsewhere. */
export function shortcutLabel(key: string, mac = isMacPlatform()): string {
  return mac ? `⌘${key.toUpperCase()}` : `Ctrl+${key.toUpperCase()}`;
}

/** The label of the primary modifier key, for a `<kbd>` pair. */
export function primaryModifierLabel(mac = isMacPlatform()): string {
  return mac ? "⌘" : "Ctrl";
}

/**
 * Whether an app-level shortcut's primary modifier, and only it, is held: Command on a
 * Mac, Control elsewhere. Control on a Mac is left to the system and to text fields.
 */
export function onlyPrimaryModifier(
  event: Pick<KeyboardEvent, "ctrlKey" | "metaKey" | "altKey" | "shiftKey">,
  mac = isMacPlatform(),
): boolean {
  if (event.altKey || event.shiftKey) return false;
  return mac ? event.metaKey && !event.ctrlKey : event.ctrlKey && !event.metaKey;
}
