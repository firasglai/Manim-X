import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TemplatesWorkspace } from "./TemplatesWorkspace";
import type { ReferenceTemplateContent, ReferenceTemplateDescriptor } from "../types/project";

const descriptor:ReferenceTemplateDescriptor={id:"permutations-combinations",version:"1.0.0",title:"Permutations vs combinations",description:"A phased combinatorics explanation.",category:"Math",tags:["combinatorics","phases"],sceneClass:"PermutationsCombinations",manimVersion:"0.20.1",sourceHash:"a".repeat(64)};
const source:ReferenceTemplateContent={descriptor,source:"from manim import *\nclass PermutationsCombinations(Scene):\n    pass\n"};

describe("TemplatesWorkspace",()=>{
  it("shows bundled references globally and filters them",()=>{
    render(<TemplatesWorkspace templates={[descriptor]} preview={null} loading={false} onRefresh={()=>{}} onPreview={()=>{}} onClosePreview={()=>{}} onCopyReference={()=>{}} onClose={()=>{}}/>);
    expect(screen.getByText("Templates")).toBeInTheDocument();
    expect(screen.getByText("Bundled global catalog")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("textbox",{name:"Search templates"}),{target:{value:"missing"}});
    expect(screen.getByText("No templates match this filter.")).toBeInTheDocument();
  });

  it("opens a simple preview modal and copies the bounded reference code",async()=>{
    const onPreview=vi.fn(); const onCopyReference=vi.fn(async()=>{}); const onClosePreview=vi.fn();
    const {rerender}=render(<TemplatesWorkspace templates={[descriptor]} preview={null} loading={false} onRefresh={()=>{}} onPreview={onPreview} onClosePreview={onClosePreview} onCopyReference={onCopyReference} onClose={()=>{}}/>);
    fireEvent.click(screen.getByRole("button",{name:"Preview"}));
    fireEvent.click(screen.getByRole("button",{name:`Copy reference for ${descriptor.title}`}));
    expect(onPreview).toHaveBeenCalledWith(descriptor.id);
    expect(onCopyReference).toHaveBeenCalledWith(descriptor.id);
    expect(await screen.findByText("Copied")).toBeInTheDocument();
    rerender(<TemplatesWorkspace templates={[descriptor]} preview={source} loading={false} onRefresh={()=>{}} onPreview={onPreview} onClosePreview={onClosePreview} onCopyReference={onCopyReference} onClose={()=>{}}/>);
    expect(screen.getByRole("dialog",{name:`Template preview: ${descriptor.title}`})).toBeInTheDocument();
    expect(screen.getByText(/class PermutationsCombinations/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Close template preview"}));
    expect(onClosePreview).toHaveBeenCalled();
  });

  it("keeps preview and reference copying available without a project",()=>{
    render(<TemplatesWorkspace templates={[descriptor]} preview={null} loading={false} onRefresh={()=>{}} onPreview={()=>{}} onClosePreview={()=>{}} onCopyReference={()=>{}} onClose={()=>{}}/>);
    expect(screen.getByRole("button",{name:"Preview"})).toBeEnabled();
    expect(screen.getByRole("button",{name:`Copy reference for ${descriptor.title}`})).toBeEnabled();
    expect(screen.getByText(`@reference:${descriptor.id}`)).toBeInTheDocument();
  });
});
