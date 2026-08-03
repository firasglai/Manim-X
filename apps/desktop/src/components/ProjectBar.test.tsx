import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProjectBar } from "./ProjectBar";

const baseProps = {
  projectName: "Course",
  dirtyCount: 0,
  onProjectNameChange: vi.fn(),
  onSave: vi.fn(),
  onExport: vi.fn(),
  exportDisabled: false,
  exporting: false,
  finalVideoReady: false,
  finalVideoOpen: false,
  onToggleFinalVideo: vi.fn(),
};

describe("ProjectBar final video control", () => {
  it("stays disabled until an exported video is available", () => {
    render(<ProjectBar {...baseProps} />);
    expect(screen.getByRole("button", { name: /final video/i })).toBeDisabled();
  });

  it("toggles the recorded final video", () => {
    const onToggleFinalVideo = vi.fn();
    render(<ProjectBar {...baseProps} finalVideoReady onToggleFinalVideo={onToggleFinalVideo} />);
    fireEvent.click(screen.getByRole("button", { name: /final video/i }));
    expect(onToggleFinalVideo).toHaveBeenCalledOnce();
  });
});
