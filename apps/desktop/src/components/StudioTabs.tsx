import { BookOpenCheck, Code2, MessageSquareText, PanelLeft, Settings2 } from "lucide-react";
import type { WorkspaceTab } from "../state/studioStore";

interface Props {
  activeTab: WorkspaceTab;
  previewOpen: boolean;
  sidebarOpen: boolean;
  onChange: (tab: WorkspaceTab) => void;
  onTogglePreview: () => void;
  onToggleSidebar: () => void;
}

export function StudioTabs({ activeTab, previewOpen, sidebarOpen, onChange, onTogglePreview, onToggleSidebar }: Props) {
  const tabs = [
    { id: "chat" as const, label: "AI Chat", icon: MessageSquareText },
    { id: "code" as const, label: "Code", icon: Code2 },
    { id: "settings" as const, label: "Settings", icon: Settings2 },
  ];

  return <div className="studio-tabs-shell">
    <button
      type="button"
      className="sidebar-toggle"
      aria-label={sidebarOpen ? "Hide main sidebar" : "Show main sidebar"}
      aria-pressed={!sidebarOpen}
      title={`${sidebarOpen ? "Hide" : "Show"} main sidebar (Ctrl+B)`}
      onClick={onToggleSidebar}
    >
      <PanelLeft size={16}/>
      <kbd>Ctrl+B</kbd>
    </button>
    <div className="studio-tabs" role="tablist" aria-label="Studio views">
      {tabs.map(({ id, label, icon: Icon }) => <button key={id} type="button" role="tab" aria-selected={activeTab === id} className={activeTab === id ? "is-active" : ""} onClick={() => onChange(id)}><Icon size={15}/>{label}</button>)}
    </div>
    <button type="button" className="preview-toggle" aria-label={previewOpen ? "Hide Preview" : "Show Preview"} aria-pressed={!previewOpen} title={`${previewOpen ? "Hide" : "Show"} Preview (Ctrl+T)`} onClick={onTogglePreview}>
      <BookOpenCheck size={16}/>
      <span>{previewOpen ? "Hide Preview" : "Show Preview"}</span>
      <kbd>Ctrl+T</kbd>
    </button>
  </div>;
}
