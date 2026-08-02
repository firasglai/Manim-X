import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { InspectorPanel } from "./InspectorPanel";
import type { DependencyReport } from "../types/agent";

const report: DependencyReport = {
  platform: "windows", checkedAt: "2026-07-30T12:00:00Z", readyForRendering: false,
  dependencies: [
    { name: "python", displayName: "Python", available: true, version: "3.11.0", executablePath: "C:/Python/python.exe", expectedVersion: ">=3.11", requiredForRendering: true, guidance: "Install Python" },
    { name: "manim", displayName: "Manim CE", available: false, version: null, executablePath: null, expectedVersion: "0.20.1", requiredForRendering: true, guidance: "Install Manim CE 0.20.1" },
  ],
};

describe("InspectorPanel", () => {
  it("shows available and missing dependency states", () => {
    render(<InspectorPanel tab="dependencies" state="ready" report={report} error={null} onTabChange={vi.fn()} onRecheck={vi.fn()} />);
    expect(screen.getByText("3.11.0")).toBeInTheDocument();
    expect(screen.getByText("Not found")).toBeInTheDocument();
    expect(screen.getByText("Install Manim CE 0.20.1")).toBeInTheDocument();
  });
  it("opens the logs tab", () => {
    const onTabChange = vi.fn();
    render(<InspectorPanel tab="dependencies" state="ready" report={report} error={null} onTabChange={onTabChange} onRecheck={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /logs/i }));
    expect(onTabChange).toHaveBeenCalledWith("logs");
  });
});
