import { History, LoaderCircle, MessageSquareText, Plus } from "lucide-react";
import type { SceneTask } from "../types/agent";

const statusLabels: Record<SceneTask["status"], string> = {
  planningEducational: "Educational planning",
  waitingEducationalApproval: "Educational review",
  planningProduction: "Visual planning",
  waitingProductionApproval: "Production review",
  generatingCode: "Generating code",
  waitingCodeReview: "Code review",
  rendering: "Rendering preview",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
  rejected: "Rejected",
};

interface Props {
  projectName: string;
  tasks: SceneTask[];
  activeTaskId: string | null;
  activeWorkTaskIds: string[];
  legacyAvailable: boolean;
  legacyOpen: boolean;
  onNewChat: () => void;
  onSelectTask: (taskId: string) => void;
  onSelectLegacy: () => void;
}

const historyTitle = (prompt: string) => prompt.trim().split(/\r?\n/, 1)[0] || "Untitled task";
const historyDate = (value: string) => {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "" : new Intl.DateTimeFormat(undefined, {month:"short", day:"numeric"}).format(date);
};

export function ProjectChatSidebar({projectName,tasks,activeTaskId,activeWorkTaskIds,legacyAvailable,legacyOpen,onNewChat,onSelectTask,onSelectLegacy}:Props) {
  const activeWork = new Set(activeWorkTaskIds);
  return <aside className="chat-history-sidebar" aria-label="Project chat history">
    <div className="chat-history-heading">
      <div><span>Project chats</span><strong title={projectName}>{projectName}</strong></div>
      <button type="button" aria-label="Start new chat" onClick={onNewChat}><Plus size={15}/></button>
    </div>
    <button type="button" className={`new-chat-row ${activeTaskId === null && !legacyOpen ? "is-active" : ""}`} onClick={onNewChat}><MessageSquareText size={15}/><span>New chat</span></button>
    <div className="chat-history-list">
      {tasks.length === 0 && !legacyAvailable && <p className="chat-history-empty">Scene-task histories will appear here after the first prompt.</p>}
      {tasks.map((task) => <button type="button" key={task.taskId} className={`chat-history-row ${activeTaskId === task.taskId ? "is-active" : ""}`} aria-pressed={activeTaskId === task.taskId} onClick={() => onSelectTask(task.taskId)}>
        <span className="chat-history-icon">{activeWork.has(task.taskId) ? <LoaderCircle className="is-spinning" size={14}/> : <MessageSquareText size={14}/>}</span>
        <span className="chat-history-copy"><strong>{historyTitle(task.prompt)}</strong><small>{task.operation === "create" ? `Create / ${task.durationSeconds}s` : `Modify / @${task.targetSceneId}`} / {statusLabels[task.status]}</small></span>
        <time dateTime={task.updatedAt}>{historyDate(task.updatedAt)}</time>
      </button>)}
      {legacyAvailable && <button type="button" className={`chat-history-row legacy-history-row ${legacyOpen ? "is-active" : ""}`} aria-pressed={legacyOpen} onClick={onSelectLegacy}>
        <span className="chat-history-icon"><History size={14}/></span>
        <span className="chat-history-copy"><strong>Legacy planning</strong><small>Read-only project history</small></span>
      </button>}
    </div>
  </aside>;
}
