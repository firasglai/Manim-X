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
