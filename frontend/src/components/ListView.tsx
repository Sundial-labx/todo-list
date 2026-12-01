import { useState } from "react";
import { ListBullets, Trash, Warning } from "@phosphor-icons/react";
import { filterTasks, sortTasks } from "../lib/filter";
import { formatCreated, formatDue } from "../lib/dates";
import { STATUS_LABEL, STATUS_ORDER, VIEWS } from "../types";
import type { Prefs, StatusId, Stats, Task } from "../types";
import { EmptyState, Section, Segmented, TaskCheck } from "./ui";

interface Props {
  tasks: Task[];
  stats: Stats;
  query: string;
  prefs: Prefs;
  setPrefs: (patch: Partial<Prefs>) => void;
  onToggle: (id: number, done: boolean) => void;
  onStatus: (id: number, status: StatusId) => void;
  onDelete: (id: number) => void;
  onClear: (scope: "completed" | "all") => void;
}

export function ListView({ tasks, stats, query, prefs, setPrefs, onToggle, onStatus, onDelete, onClear }: Props) {
  const [confirming, setConfirming] = useState(false);
  const visible = sortTasks(filterTasks(tasks, { view: prefs.view, query }), "Newest");

  return (
    <div className="stack view-enter">
      <div className="progress">
        <div className="progress__meta">
          <span>Progress</span>
          <span>{stats.pct}%</span>
        </div>
        <div className="progress__track" role="progressbar" aria-valuenow={stats.pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="progress__fill" style={{ width: `${stats.pct}%` }} />
        </div>
      </div>

      <Segmented label="View" options={VIEWS} value={prefs.view} onChange={(view) => setPrefs({ view })} />
      <Section title={prefs.view} count={visible.length} />

      {visible.length === 0 && (
        <EmptyState icon={ListBullets} title="No tasks here" sub="Add a task, or change the view above." />
      )}
      {visible.map((t) => (
        <div key={t.id} className="card list-card">
          <TaskCheck checked={t.done} label={t.text} onChange={(done) => onToggle(t.id, done)} />
          <div>
            <div className="cell">{t.assignee || "—"}</div>
            <div className="meta">
              Added {formatCreated(t.created)} &middot; Due {formatDue(t.due)}
            </div>
          </div>
          <select
            className="select"
            aria-label={`Status for ${t.text}`}
            value={t.status}
            onChange={(e) => onStatus(t.id, e.target.value as StatusId)}
          >
            {STATUS_ORDER.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="icon-btn icon-btn--danger"
            title="Delete task"
            aria-label={`Delete task: ${t.text}`}
            onClick={() => onDelete(t.id)}
          >
            <Trash size={18} />
          </button>
        </div>
      ))}

      {tasks.length > 0 &&
        (confirming ? (
          <div className="confirm" role="alertdialog" aria-label="Confirm clear all">
            <Warning size={22} weight="fill" aria-hidden />
            <span className="confirm__msg">Delete all {stats.total} tasks? This can&apos;t be undone.</span>
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => {
                onClear("all");
                setConfirming(false);
              }}
            >
              Yes, clear everything
            </button>
            <button type="button" className="btn" onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </div>
        ) : (
          <div className="bulk">
            <button type="button" className="btn" disabled={stats.completed === 0} onClick={() => onClear("completed")}>
              Clear completed
            </button>
            <button type="button" className="btn btn--danger" onClick={() => setConfirming(true)}>
              Clear all
            </button>
          </div>
        ))}
    </div>
  );
}
