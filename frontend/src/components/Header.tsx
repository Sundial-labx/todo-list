import { useState } from "react";
import type { FormEvent } from "react";
import { CheckSquareOffset, DownloadSimple, MagnifyingGlass, Plus } from "@phosphor-icons/react";
import { api } from "../api";
import { MAX_ASSIGNEE, MAX_TEXT, STATUS_LABEL, STATUS_ORDER } from "../types";
import type { NewTask, StatusId } from "../types";
import { useToast } from "./Toasts";

interface HeaderProps {
  showSearch: boolean;
  showAdd: boolean;
  query: string;
  creating: boolean;
  onToggleSearch: () => void;
  onToggleAdd: () => void;
  onQuery: (q: string) => void;
  onCreate: (task: NewTask) => Promise<unknown>;
}

export function Header(p: HeaderProps) {
  return (
    <>
      <header className="header">
        <div className="brand">
          <span className="brand__mark" aria-hidden>
            <CheckSquareOffset size={22} weight="bold" />
          </span>
          <h1 className="title">Task Manager</h1>
        </div>
        <div className="actions">
          <button type="button" className="btn" aria-pressed={p.showSearch} onClick={p.onToggleSearch}>
            <MagnifyingGlass size={18} aria-hidden /> Search
          </button>
          <button type="button" className="btn" aria-pressed={p.showAdd} onClick={p.onToggleAdd}>
            <Plus size={18} aria-hidden /> Add
          </button>
          <a className="btn" href={api.exportUrl} download="tasks.csv">
            <DownloadSimple size={18} aria-hidden /> Export
          </a>
        </div>
      </header>

      {p.showSearch && (
        <label className="search view-enter">
          <MagnifyingGlass size={18} aria-hidden />
          <span className="sr-only">Search tasks</span>
          <input
            className="input"
            autoFocus
            value={p.query}
            maxLength={MAX_TEXT}
            placeholder="Search by task or assignee"
            onChange={(e) => p.onQuery(e.target.value)}
          />
        </label>
      )}
      {p.showAdd && <AddTaskForm creating={p.creating} onCreate={p.onCreate} />}
    </>
  );
}

function AddTaskForm({ creating, onCreate }: { creating: boolean; onCreate: (t: NewTask) => Promise<unknown> }) {
  const { push } = useToast();
  const [text, setText] = useState("");
  const [assignee, setAssignee] = useState("");
  const [status, setStatus] = useState<StatusId>("todo");
  const [due, setDue] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!text.trim()) {
      push("info", "Please enter a task first.");
      return;
    }
    try {
      await onCreate({ text, assignee, status, due: due || null });
      setText("");
      setAssignee("");
      setDue("");
      setStatus("todo");
    } catch {
      /* the mutation already showed an error toast; keep the form filled in */
    }
  }

  return (
    <form className="add-card" onSubmit={submit}>
      <label className="field">
        <span>Task</span>
        <input
          className="input"
          autoFocus
          value={text}
          maxLength={MAX_TEXT}
          placeholder="What needs to be done?"
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      <div className="add-card__grid">
        <label className="field">
          <span>Assignee</span>
          <input
            className="input"
            value={assignee}
            maxLength={MAX_ASSIGNEE}
            placeholder="Optional"
            onChange={(e) => setAssignee(e.target.value)}
          />
        </label>
        <label className="field">
          <span>Status</span>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value as StatusId)}>
            {STATUS_ORDER.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Due date</span>
          <input className="input" type="date" value={due} onChange={(e) => setDue(e.target.value)} />
        </label>
      </div>
      <div className="add-card__foot">
        <span className="hint">
          {text.length}/{MAX_TEXT}
        </span>
        <button type="submit" className="btn btn--primary" disabled={creating}>
          <Plus size={16} weight="bold" aria-hidden /> {creating ? "Adding..." : "Add task"}
        </button>
      </div>
    </form>
  );
}
