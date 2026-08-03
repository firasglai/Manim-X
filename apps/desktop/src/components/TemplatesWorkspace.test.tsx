import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TemplatesWorkspace } from "./TemplatesWorkspace";
import type { TemplateContent, TemplateLibrarySnapshot } from "../types/project";

const descriptor = {
  schemaVersion: 1 as const,
  id: "circle-transformation",
  version: "1.0.0",
  title: "Circle Transformation",
  description: "Transform a circle into a square.",
  tags: ["geometry", "transformation"],
  sceneClass: "CircleTransformation",
  manimVersion: "0.20.1",
  supportedAspectRatios: ["16:9", "9:16", "1:1"] as Array<"16:9" | "9:16" | "1:1">,
  codePath: "circle-transformation/scene.py",
  thumbnailPath: "circle-transformation/thumbnail.png",
  codeHash: "a".repeat(64),
  origin: "evs" as const,
  license: "Original Educational Video Studio template",
};
const snapshot: TemplateLibrarySnapshot = {
  initialized: true,
  library: { manifestPath: "templates/manifest.json", packId: "evs-default", packVersion: "1.0.0", manifestHash: "b".repeat(64) },
  templates: [{ descriptor, compatible: true, compatibilityErrors: [] }],
  errors: [],
};
const source: TemplateContent = { descriptor, source: "from manim import Scene\nclass CircleTransformation(Scene):\n    pass\n" };

describe("TemplatesWorkspace", () => {
  it("initializes older projects explicitly", () => {
    const onInitialize = vi.fn();
    render(<TemplatesWorkspace projectOpen snapshot={{ initialized:false, library:null, templates:[], errors:[] }} source={null} loading={false} thumbnailUrl={() => null} onInitialize={onInitialize} onRefresh={() => {}} onPreview={() => {}} onCreate={() => {}}/>);
    fireEvent.click(screen.getByRole("button", { name: "Initialize Template Library" }));
    expect(onInitialize).toHaveBeenCalledOnce();
  });

  it("filters, previews, and creates compatible project templates", () => {
    const onPreview = vi.fn();
    const onCreate = vi.fn();
    const { rerender } = render(<TemplatesWorkspace projectOpen snapshot={snapshot} source={null} loading={false} thumbnailUrl={() => "asset://thumb"} onInitialize={() => {}} onRefresh={() => {}} onPreview={onPreview} onCreate={onCreate}/>);
    expect(screen.getByText("evs-default")).toBeInTheDocument();
    expect(screen.getByAltText("Circle Transformation template thumbnail")).toHaveAttribute("src", "asset://thumb");
    fireEvent.change(screen.getByRole("textbox", { name: "Search templates" }), { target: { value: "missing" } });
    expect(screen.getByText("No templates match this filter.")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("textbox", { name: "Search templates" }), { target: { value: "circle" } });
    fireEvent.click(screen.getByRole("button", { name: /Preview source/i }));
    fireEvent.click(screen.getByRole("button", { name: /Create scene/i }));
    expect(onPreview).toHaveBeenCalledWith("circle-transformation");
    expect(onCreate).toHaveBeenCalledWith("circle-transformation", "Circle Transformation");
    rerender(<TemplatesWorkspace projectOpen snapshot={snapshot} source={source} loading={false} thumbnailUrl={() => null} onInitialize={() => {}} onRefresh={() => {}} onPreview={onPreview} onCreate={onCreate}/>);
    expect(screen.getByText(/class CircleTransformation/)).toBeInTheDocument();
  });

  it("shows structured compatibility errors and disables creation", () => {
    const invalid: TemplateLibrarySnapshot = { ...snapshot, templates: [{ descriptor, compatible:false, compatibilityErrors:["Requires Manim 0.20.1."] }], errors:[{ code:"INVALID_TEMPLATE_LIBRARY", message:"Hash mismatch." }] };
    render(<TemplatesWorkspace projectOpen snapshot={invalid} source={null} loading={false} thumbnailUrl={() => null} onInitialize={() => {}} onRefresh={() => {}} onPreview={() => {}} onCreate={() => {}}/>);
    expect(screen.getByRole("alert")).toHaveTextContent("INVALID_TEMPLATE_LIBRARY");
    expect(screen.getByText("Requires Manim 0.20.1.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Create scene/i })).toBeDisabled();
  });
});
