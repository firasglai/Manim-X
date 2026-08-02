import { useRef, useState } from "react";
import {
  ArrowUp,
  FilePlus2,
  ImagePlus,
  MessageSquareText,
  Paperclip,
  RotateCcw,
  X,
} from "lucide-react";

interface Attachment {
  id: string;
  name: string;
  kind: string;
}

interface ChatMessage {
  id: string;
  role: "user" | "system";
  text: string;
}

export function EditWorkspace() {
  const [prompt, setPrompt] = useState("");
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const fileInput = useRef<HTMLInputElement>(null);
  const mediaInput = useRef<HTMLInputElement>(null);

  const addFiles = (files: FileList | null) => {
    if (!files) return;
    const next = Array.from(files).map((file) => ({
      id: `${file.name}-${file.lastModified}`,
      name: file.name,
      kind: file.type || "file",
    }));
    setAttachments((current) => [...current, ...next]);
  };

  const sendPrompt = () => {
    const text = prompt.trim();
    if (!text) return;
    setMessages((current) => [
      ...current,
      { id: `user-${Date.now()}`, role: "user", text },
      {
        id: `system-${Date.now()}`,
        role: "system",
        text: "Draft captured locally. AI generation will connect after the manual render workflow is complete.",
      },
    ]);
    setPrompt("");
  };

  return (
    <section className="edit-workspace" aria-label="AI conversation workspace">
      <div className="conversation-heading">
        <div><MessageSquareText size={15} /><strong>New conversation</strong></div>
        <span>Local draft</span>
      </div>

      <div className="conversation-body" aria-live="polite">
        {messages.length === 0 ? (
          <div className="conversation-empty">
            <span className="empty-icon"><MessageSquareText size={22} /></span>
            <strong>Build the next explanation</strong>
            <p>Describe a Manim scene, ask for a change, or attach reference material. Nothing leaves this device in this UI increment.</p>
          </div>
        ) : (
          <div className="message-list">
            {messages.map((message) => (
              <article key={message.id} className={`message ${message.role}`}>
                <span>{message.role === "user" ? "You" : "Studio"}</span>
                <p>{message.text}</p>
              </article>
            ))}
          </div>
        )}
      </div>

      <div className="composer-shell">
        {attachments.length > 0 && (
          <div className="attachment-list">
            {attachments.map((attachment) => (
              <span key={attachment.id} className="attachment-chip" title={attachment.kind}>
                <Paperclip size={13} /> {attachment.name}
                <button type="button" aria-label={`Remove ${attachment.name}`} onClick={() => setAttachments((current) => current.filter((item) => item.id !== attachment.id))}><X size={12} /></button>
              </span>
            ))}
          </div>
        )}
        <textarea
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              sendPrompt();
            }
          }}
          placeholder="Ask for a Manim visualization..."
          aria-label="Conversation prompt"
        />
        <div className="composer-actions">
          <div>
            <button type="button" className="composer-icon-button" aria-label="Clear draft" onClick={() => { setPrompt(""); setMessages([]); }}><RotateCcw size={16} /></button>
            <button type="button" onClick={() => fileInput.current?.click()}><FilePlus2 size={15} /> Attach file</button>
            <button type="button" onClick={() => mediaInput.current?.click()}><ImagePlus size={15} /> Add image or video</button>
          </div>
          <button type="button" className="send-button" aria-label="Send prompt" disabled={!prompt.trim()} onClick={sendPrompt}><ArrowUp size={18} /></button>
        </div>
        <input ref={fileInput} className="visually-hidden" type="file" multiple onChange={(event) => { addFiles(event.target.files); event.target.value = ""; }} />
        <input ref={mediaInput} className="visually-hidden" type="file" accept="image/*,video/*" multiple onChange={(event) => { addFiles(event.target.files); event.target.value = ""; }} />
      </div>
    </section>
  );
}
