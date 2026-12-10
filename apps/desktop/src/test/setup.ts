import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

vi.mock("sonner", () => ({
  toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }),
  Toaster: () => null,
}));

afterEach(() => cleanup());

// jsdom has no CSS.supports; ui-sdk feature-detects with it.
if (typeof CSS === "undefined" || typeof CSS.supports !== "function") {
  Object.defineProperty(globalThis, "CSS", { value: { ...(globalThis as { CSS?: object }).CSS, supports: () => false, escape: (value: string) => value }, configurable: true });
}

// jsdom implements no Web Animations API, so `Element.getAnimations` is absent.
// `@ui-sdk/core` calls it when a popup animates out, from a store notification
// rather than from inside a test's own call stack — so the resulting TypeError
// surfaces as an unhandled exception and fails the run even though every
// assertion passed. An empty list is the honest answer here: nothing animates
// in jsdom, so there is nothing to wait for.
if (typeof Element !== "undefined" && typeof Element.prototype.getAnimations !== "function") {
  Element.prototype.getAnimations = function getAnimations() { return []; };
}
if (typeof Document !== "undefined" && typeof Document.prototype.getAnimations !== "function") {
  Document.prototype.getAnimations = function getAnimations() { return []; };
}
