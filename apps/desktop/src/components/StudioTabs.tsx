import { BookOpenCheck, Code2, MessageSquareText, Settings2 } from "lucide-react";
import type { WorkspaceTab } from "../state/studioStore";
interface Props { activeTab: WorkspaceTab; onChange: (tab: WorkspaceTab) => void; }
export function StudioTabs({activeTab,onChange}:Props) {
  const tabs = [
    {id:"edit" as const,label:"Edit",icon:MessageSquareText},
    {id:"code" as const,label:"Code",icon:Code2},
    {id:"planning" as const,label:"Planning",icon:BookOpenCheck},
    {id:"settings" as const,label:"Settings",icon:Settings2},
  ];
  return <div className="studio-tabs" role="tablist" aria-label="Studio views">{tabs.map(({id,label,icon:Icon}) => <button key={id} type="button" role="tab" aria-selected={activeTab===id} className={activeTab===id?"is-active":""} onClick={()=>onChange(id)}><Icon size={15}/>{label}</button>)}</div>;
}
