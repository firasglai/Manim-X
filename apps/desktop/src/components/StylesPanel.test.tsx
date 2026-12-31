import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { SceneTask } from "../types/agent";
import type { VisualPreset } from "../types/project";
import { StylesPanel } from "./StylesPanel";

const dark = { id: "fractions-dark", name: "Dark grid", version: "1.0.0" } as VisualPreset;
const light = { id: "matter-light", name: "Light graph paper", version: "1.0.0" } as VisualPreset;
const plan = (overrides: Partial<SceneTask>) => ({ taskId: "plan_1", workflowMode: "project-education", status: "completed", artifacts: {}, ...overrides }) as SceneTask;

function show(overrides: Partial<React.ComponentProps<typeof StylesPanel>> = {}) {
  const props = { planTask: null, activePreset: null, runningTaskId: null, onSelect: vi.fn(async () => {}), onApply: vi.fn(async () => {}), onOpenProjectPlan: vi.fn(), ...overrides };
  return { props, ...render(<StylesPanel {...props}/>) };
}
const choice = (name: RegExp) => screen.getByRole("button", { name });

describe("StylesPanel", () => {
  it("shows the current style and offers the Teaching plan chat when there is no plan", () => {
    const { props } = show({ activePreset: dark });
    expect(screen.getByRole("heading", { name: "Styles" })).toBeInTheDocument();
    expect(screen.getByText("Dark grid")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Visual preset choices" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open Teaching plan" }));
    expect(props.onOpenProjectPlan).toHaveBeenCalledTimes(1);
  });

  it("shows the presets but does not allow a change while the plan is working", () => {
    const { props } = show({ planTask: plan({ status: "planningEducation" as SceneTask["status"] }), activePreset: dark, runningTaskId: "plan_1" });
    expect(choice(/^Dark grid/)).toBeDisabled();
    expect(choice(/^Light graph paper/)).toBeDisabled();
    fireEvent.click(choice(/^Light graph paper/));
    expect(props.onSelect).not.toHaveBeenCalled();
    expect(screen.getByText(/An AI task is working/)).toBeInTheDocument();
  });

  it("selects a style on a plan awaiting approval without offering Apply", async () => {
    const { props } = show({ planTask: plan({ status: "waitingEducationalApproval", presetSelection: light, presetSelectionApplied: false }) });
    expect(screen.getByRole("status")).toHaveTextContent("Takes effect when you approve the teaching plan.");
    expect(screen.queryByRole("button", { name: "Apply project style" })).not.toBeInTheDocument();
    fireEvent.click(choice(/^Dark grid/));
    await waitFor(() => expect(props.onSelect).toHaveBeenCalledWith("plan_1", "fractions-dark"));
  });

  it("uses another style on an approved plan only after Apply", async () => {
    const { props, rerender } = show({ planTask: plan({}), activePreset: dark });
    fireEvent.click(choice(/^Light graph paper/));
    await waitFor(() => expect(props.onSelect).toHaveBeenCalledWith("plan_1", "matter-light"));
    expect(props.onApply).not.toHaveBeenCalled();
    rerender(<StylesPanel {...props} planTask={plan({ presetSelection: light, presetSelectionApplied: false })}/>);
    expect(choice(/^Light graph paper/)).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(/Existing scenes keep their accepted style/)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Apply project style" }));
    await waitFor(() => expect(props.onApply).toHaveBeenCalledWith("plan_1"));
  });

  it("shows a rejected choice or Apply in the panel and keeps the previous style selected", async () => {
    const { props, rerender } = show({ planTask: plan({}), activePreset: dark, onSelect: vi.fn().mockRejectedValue(new Error("Preset files are missing")), onApply: vi.fn().mockRejectedValue(new Error("The plan changed")) });
    fireEvent.click(choice(/^Light graph paper/));
    expect(await screen.findByRole("alert")).toHaveTextContent("Preset files are missing");
    expect(choice(/^Dark grid/)).toHaveAttribute("aria-pressed", "true");
    expect(choice(/^Light graph paper/)).toHaveAttribute("aria-pressed", "false");
    rerender(<StylesPanel {...props} planTask={plan({ presetSelection: light, presetSelectionApplied: false })}/>);
    fireEvent.click(await screen.findByRole("button", { name: "Apply project style" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("The plan changed"));
  });
});
