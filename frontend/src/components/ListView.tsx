import { useState } from "react";
import { ListBullets, Trash, Warning } from "@phosphor-icons/react";

import { filterTasks, sortTasks } from "../lib/filter";
import { formatCreated } from "../lib/dates";
import { STATUS_LABEL, STATUS_ORDER, VIEWS } from "../types";
import type { Prefs, StatusId, Stats, Task, TaskPatch } from "../types";
import { EmptyState, Segmented } from "./ui";
import { EditableTitle, InlineDate } from "./InlineEdit";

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
  onUpdate: (id: number, patch: TaskPatch) => void;
}

export function ListView({
  tasks,
  stats,
  query,
  prefs,
  setPrefs,
  onToggle,
  onStatus,
  onDelete,
  onClear,
  onUpdate,
}: Props) {
  const [confirming, setConfirming] = useState(false);

  const visible = sortTasks(
    filterTasks(tasks, { view: prefs.view, query }),
    "Newest"
  );

  return (
    <div className="stack view-enter list-view list-view--register">
      <section className="card list-progress">
        <div className="list-progress__top">
          <div>
            <span className="list-progress__eyebrow">
              YOUR PROGRESS
            </span>
            <h3 className="list-progress__title">
              Task completion
            </h3>
            <p className="list-progress__description">
              Keep track of how much work you've finished.
            </p>
          </div>

          <div className="list-progress__percentage">
            <span>{stats.pct}</span>
            <small>%</small>
          </div>
        </div>

        <div
          className="list-progress__track"
          role="progressbar"
          aria-label="Overall task progress"
          aria-valuenow={stats.pct}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className="list-progress__fill"
            style={{ width: `${stats.pct}%` }}
          />
        </div>

        <div className="list-progress__bottom">
          <span>
            <strong>{stats.completed}</strong> completed
          </span>
          <span>
            <strong>{Math.max(0, stats.total - stats.completed)}</strong>{" "}
            remaining
          </span>
          <span>{stats.total} total tasks</span>
        </div>
      </section>

      <div className="list-view__toolbar">
        <div className="list-view__heading-group">
          <h2 className="list-view__heading">All tasks</h2>
          <span className="list-view__count">
            {visible.length} {visible.length === 1 ? "task" : "tasks"}
          </span>
        </div>

        <Segmented
          label="View"
          options={VIEWS}
          value={prefs.view}
          onChange={(view) => setPrefs({ view })}
        />
      </div>

      <section className="card list-view__content">
        {visible.length === 0 ? (
          <div className="list-view__empty">
            <EmptyState
              icon={ListBullets}
              title="No tasks here"
              sub="Add a task, or change the view above."
            />
          </div>
        ) : (
          <div className="list-view__tasks">
            {visible.map((task) => (
              <article
                key={task.id}
                className={`list-card${
                  task.done ? " list-card--done" : ""
                }`}
              >
                <div className="list-card__main">
                  <div className="list-card__task">
                    <EditableTitle
                      task={task}
                      onToggle={onToggle}
                      onRename={(id, text) => onUpdate(id, { text })}
                    />
                  </div>

                  <div className="list-card__meta">
                    <span className="list-card__assignee">
                      {task.assignee || "Unassigned"}
                    </span>
                    <span className="list-card__separator">·</span>
                    <span>Added {formatCreated(task.created)}</span>
                    <span className="list-card__separator">·</span>
                    <span>
                      Due{" "}
                      <InlineDate
                        task={task}
                        onChange={(id, due) => onUpdate(id, { due })}
                      />
                    </span>
                  </div>
                </div>

                <div className="list-card__actions">
                  <select
                    className="select list-card__status"
                    aria-label={`Status for ${task.text}`}
                    value={task.status}
                    onChange={(event) =>
                      onStatus(
                        task.id,
                        event.target.value as StatusId
                      )
                    }
                  >
                    {STATUS_ORDER.map((status) => (
                      <option key={status} value={status}>
                        {STATUS_LABEL[status]}
                      </option>
                    ))}
                  </select>

                  <button
                    type="button"
                    className="icon-btn icon-btn--danger list-card__delete"
                    title="Delete task"
                    aria-label={`Delete task: ${task.text}`}
                    onClick={() => onDelete(task.id)}
                  >
                    <Trash size={17} />
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {tasks.length > 0 && (
        confirming ? (
          <div
            className="confirm list-view__confirm"
            role="alertdialog"
            aria-label="Confirm clear all"
          >
            <Warning size={22} weight="fill" aria-hidden />

            <span className="confirm__msg">
              Delete all {stats.total} tasks? This can't be undone.
            </span>

            <div className="list-view__confirm-actions">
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

              <button
                type="button"
                className="btn"
                onClick={() => setConfirming(false)}
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <div className="list-view__bulk">
            <div>
              <span className="list-view__bulk-label">
                TASK CLEANUP
              </span>
              <p>Remove tasks you no longer need.</p>
            </div>

            <div className="bulk">
              <button
                type="button"
                className="btn"
                disabled={stats.completed === 0}
                onClick={() => onClear("completed")}
              >
                Clear completed
              </button>

              <button
                type="button"
                className="btn btn--danger"
                onClick={() => setConfirming(true)}
              >
                Clear all
              </button>
            </div>
          </div>
        )
      )}
    </div>
  );
}