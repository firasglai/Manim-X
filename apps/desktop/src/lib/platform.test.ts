import { describe, expect, it } from "vitest";
import { isMacPlatform, onlyPrimaryModifier, primaryModifierLabel, shortcutLabel } from "./platform";

const MAC = { platform: "MacIntel", userAgent: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15" };
const WINDOWS = { platform: "Win32", userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Edg/131.0" };
const keys = (over: Partial<Record<"ctrlKey" | "metaKey" | "altKey" | "shiftKey", boolean>>) =>
  ({ ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...over });

describe("platform detection", () => {
  it("recognises a Mac WebKit view and a Windows WebView2", () => {
    expect(isMacPlatform(MAC)).toBe(true);
    expect(isMacPlatform({ userAgent: MAC.userAgent })).toBe(true);
    expect(isMacPlatform(WINDOWS)).toBe(false);
    expect(isMacPlatform(undefined)).toBe(false);
  });

  it("labels shortcuts with the platform's modifier", () => {
    expect(shortcutLabel("b", true)).toBe("⌘B");
    expect(shortcutLabel("t", false)).toBe("Ctrl+T");
    expect(primaryModifierLabel(true)).toBe("⌘");
    expect(primaryModifierLabel(false)).toBe("Ctrl");
  });

  it("accepts Command alone on a Mac and Control alone elsewhere", () => {
    expect(onlyPrimaryModifier(keys({ metaKey: true }), true)).toBe(true);
    expect(onlyPrimaryModifier(keys({ ctrlKey: true }), true)).toBe(false);
    expect(onlyPrimaryModifier(keys({ ctrlKey: true }), false)).toBe(true);
    expect(onlyPrimaryModifier(keys({ metaKey: true }), false)).toBe(false);
    expect(onlyPrimaryModifier(keys({ metaKey: true, shiftKey: true }), true)).toBe(false);
    expect(onlyPrimaryModifier(keys({ ctrlKey: true, altKey: true }), false)).toBe(false);
  });
});
