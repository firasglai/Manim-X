import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("@monaco-editor/react", () => ({
  default: ({ value, onChange }: { value: string; onChange: (value: string) => void }) => <textarea aria-label="Python code editor" value={value} onChange={(event) => onChange(event.target.value)} />,
}));

describe("Studio workflow", () => {
  it("keeps sample work local while exposing code, planning, and settings", () => {
    render(<App />);
    const prompt = screen.getByRole("textbox", { name: "Conversation prompt" });
    fireEvent.change(prompt, { target: { value: "Animate the energy equation" } }); fireEvent.keyDown(prompt, { key: "Enter" });
    expect(screen.getByText("Animate the energy equation")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /code/i }));
    fireEvent.click(screen.getAllByText("Energy equation")[0].closest("button")!);
    expect((screen.getByRole("textbox", { name: "Python code editor" }) as HTMLTextAreaElement).value).toContain("class GenScene");
    expect(screen.getByRole("button", { name: /Render preview/i })).toBeDisabled();

    fireEvent.click(screen.getByRole("tab", { name: /planning/i }));
    expect(screen.getByText(/No provider or network call is available/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /settings/i })); fireEvent.click(screen.getByRole("button", { name: /Reels & Shorts/i }));
    expect(screen.getByRole("button", { name: /Reels & Shorts/i })).toHaveClass("is-selected");
    expect(screen.getByRole("combobox", { name: /Generator model/i })).toHaveValue("manual");
  });
});