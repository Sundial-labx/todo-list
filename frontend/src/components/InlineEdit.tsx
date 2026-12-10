import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { PencilSimple, X } from "@phosphor-icons/react";
import { formatDue } from "../lib/dates";
import { MAX_TEXT } from "../types";
import type { Task } from "../types";
import { DueBadge, TaskCheck } from "./ui";

// The date picker accepts years far outside anything useful; reject typos like 20256.
const MIN_DATE = "1970-01-01";
const MAX_DATE = "2100-12-31";

/**
 * The task name with a pencil beside it. Pencil (or nothing else) starts editing: clicking the
 * name itself still ticks the task done, exactly as before.
 * Enter or leaving the field saves, Escape cancels, an empty name is ignored.
 */
export function EditableTitle({
  task,
  onToggle,
  onRename,
}: {
  task: Pick<Task, "id" | "text" | "done">;
  onToggle: (id: number, done: boolean) => void;
  onRename: (id: number, text: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const penRef = useRef<HTMLButtonElement>(null);
  const finished = useRef(true); // guards against Enter and blur both saving
  const refocusPen = useRef(false);

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus();
      inputRef.current?.select();
    } else if (refocusPen.current) {
      refocusPen.current = false;
      penRef.current?.focus();
    }
  }, [editing]);

  const start = () => {
    finished.current = false;
    setDraft(task.text);
    setEditing(true);
  };

  const finish = (save: boolean, viaKeyboard: boolean) => {
    if (finished.current) return;
    finished.current = true;
    refocusPen.current = viaKeyboard;
    setEditing(false);
    const text = draft.replace(/\s+/g, " ").trim();
    if (save && text && text !== task.text) onRename(task.id, text);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" && !event.nativeEvent.isComposing) {
      event.preventDefault();
      finish(true, true);
    } else if (event.key === "Escape") {
      event.stopPropagation();
      finish(false, true);
    }
  };

  if (editing) {
    return (
      <div className="task-title task-title--editing">
        <TaskCheck
          checked={task.done}
          label={task.text}
          hideLabel
          onChange={(done) => onToggle(task.id, done)}
        />
        <input
          ref={inputRef}
          className="input task-title__input"
          value={draft}
          maxLength={MAX_TEXT}
          aria-label={`Rename task: ${task.text}`}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          onBlur={() => finish(true, false)}
        />
      </div>
    );
  }

  return (
    <div className="task-title">
      <TaskCheck
        checked={task.done}
        label={task.text}
        onChange={(done) => onToggle(task.id, done)}
      />
      <button
        ref={penRef}
        type="button"
        className="icon-btn icon-btn--sm task-title__edit"
        title="Rename task"
        aria-label={`Rename task: ${task.text}`}
        onClick={start}
      >
        <PencilSimple size={15} />
      </button>
    </div>
  );
}

/**
 * A due date you can click to change. Pass `today` to show the coloured due badge (overdue, today,
 * ...); leave it out to show plain text. Enter or leaving the field saves, Escape cancels, and the
 * cross removes the date.
 */
export function InlineDate({
  task,
  today,
  onChange,
}: {
  task: Pick<Task, "id" | "text" | "done" | "due">;
  today?: string;
  onChange: (id: number, due: string | null) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const finished = useRef(true);
  const refocusButton = useRef(false);

  useEffect(() => {
    if (editing) {
      const input = inputRef.current;
      input?.focus();
      try {
        (input as (HTMLInputElement & { showPicker?: () => void }) | null)?.showPicker?.();
      } catch {
        /* some browsers only allow the picker after a click; the field still works */
      }
    } else if (refocusButton.current) {
      refocusButton.current = false;
      buttonRef.current?.focus();
    }
  }, [editing]);

  const start = () => {
    finished.current = false;
    setDraft(task.due ?? "");
    setEditing(true);
  };

  const finish = (save: boolean, viaKeyboard: boolean) => {
    if (finished.current) return;
    finished.current = true;
    refocusButton.current = viaKeyboard;
    const half = inputRef.current?.validity.badInput ?? false; // typed only part of a date
    setEditing(false);
    if (!save || half) return;
    if (draft !== "" && (draft < MIN_DATE || draft > MAX_DATE)) return;
    if (draft !== (task.due ?? "")) onChange(task.id, draft || null);
  };

  const clear = () => {
    if (finished.current) return;
    finished.current = true;
    refocusButton.current = true;
    setEditing(false);
    if (task.due) onChange(task.id, null);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      finish(true, true);
    } else if (event.key === "Escape") {
      event.stopPropagation();
      finish(false, true);
    }
  };

  if (editing) {
    return (
      <span className="inline-date inline-date--editing">
        <input
          ref={inputRef}
          type="date"
          className="input inline-date__input"
          value={draft}
          min={MIN_DATE}
          max={MAX_DATE}
          aria-label={`Due date for ${task.text}`}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          onBlur={() => finish(true, false)}
        />
        {task.due && (
          <button
            type="button"
            className="icon-btn icon-btn--sm"
            title="Remove due date"
            aria-label="Remove due date"
            onMouseDown={(event) => event.preventDefault()} // keep focus so blur does not save first
            onClick={clear}
          >
            <X size={14} />
          </button>
        )}
      </span>
    );
  }

  return (
    <button
      ref={buttonRef}
      type="button"
      className="inline-date"
      title="Change due date"
      aria-label={`Change due date for ${task.text} (now ${formatDue(task.due)})`}
      onClick={start}
    >
      {today ? <DueBadge task={task} today={today} /> : <span>{formatDue(task.due)}</span>}
    </button>
  );
}