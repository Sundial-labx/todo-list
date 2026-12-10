import { useEffect, useState } from "react";
import {
  ArrowsDownUp,
  ClipboardText,
  FunnelSimple,
  Trash,
} from "@phosphor-icons/react";

import { filterTasks, sortTasks } from "../lib/filter";
import { SORTS, STATUS_LABEL, STATUS_ORDER, VIEWS } from "../types";
import type { Prefs, StatusId, Task, TaskPatch } from "../types";
import {
  Assignee,
  EmptyState,
  Popover,
  Segmented,
  StatusPill,
} from "./ui";
import { EditableTitle, InlineDate } from "./InlineEdit";

const PAGE = 8;

interface Props {
  tasks: Task[];
  today: string;
  query: string;
  prefs: Prefs;
  setPrefs: (patch: Partial<Prefs>) => void;
  onToggle: (id: number, done: boolean) => void;
  onDelete: (id: number) => void;
  onUpdate: (id: number, patch: TaskPatch) => void;
}

export function OverviewTable({
  tasks,
  today,
  query,
  prefs,
  setPrefs,
  onToggle,
  onDelete,
  onUpdate,
}: Props) {
  const [limit, setLimit] = useState(PAGE);

  useEffect(() => {
    setLimit(PAGE);
  }, [prefs.view, prefs.sort, prefs.statuses, query]);

  const visible = sortTasks(
    filterTasks(tasks, {
      view: prefs.view,
      query,
      statuses: prefs.statuses,
    }),
    prefs.sort
  );

  const displayed = visible.slice(0, limit);

  const toggleStatus = (status: StatusId) => {
    setPrefs({
      statuses: prefs.statuses.includes(status)
        ? prefs.statuses.filter((item) => item !== status)
        : [...prefs.statuses, status],
    });
  };

  let empty: [string, string] | null = null;

  if (!visible.length) {
    if (!tasks.length) {
      empty = ["No tasks yet", "Use Add to create your first task."];
    } else if (query || prefs.statuses.length) {
      empty = [
        "No matching tasks",
        "Try clearing the search or the status filter.",
      ];
    } else if (prefs.view === "Active") {
      empty = ["All caught up!", "Nothing left to do. Nice work."];
    } else {
      empty = [
        "Nothing completed yet",
        "Finish a task and it will show up here.",
      ];
    }
  }

  return (
    <section className="overview-table overview-table--editorial">
      <div className="editorial__header">
        <div className="editorial__heading">
          <h2>My tasks</h2>
          <span className="editorial__total">
            {visible.length} {visible.length === 1 ? "task" : "tasks"}
          </span>
        </div>

        <div className="editorial__toolbar">
          <Segmented
            label="View"
            options={VIEWS}
            value={prefs.view}
            onChange={(view) => setPrefs({ view })}
          />

          <div className="editorial__controls">
            <Popover
              label="Filter"
              icon={FunnelSimple}
              badge={prefs.statuses.length}
            >
              <div role="group" aria-label="Filter by status">
                {STATUS_ORDER.map((status) => (
                  <button
                    key={status}
                    type="button"
                    role="checkbox"
                    aria-checked={prefs.statuses.includes(status)}
                    className="pop__item"
                    onClick={() => toggleStatus(status)}
                  >
                    <span className="check__box" aria-hidden>
                      {prefs.statuses.includes(status) && "✓"}
                    </span>
                    {STATUS_LABEL[status]}
                  </button>
                ))}
              </div>

              {prefs.statuses.length > 0 && (
                <div className="pop__foot">
                  <button
                    type="button"
                    className="pop__item"
                    onClick={() => setPrefs({ statuses: [] })}
                  >
                    Clear filter
                  </button>
                </div>
              )}
            </Popover>

            <Popover label="Sort" icon={ArrowsDownUp}>
              <div role="radiogroup" aria-label="Sort by">
                {SORTS.map((sort) => (
                  <button
                    key={sort}
                    type="button"
                    role="radio"
                    aria-checked={prefs.sort === sort}
                    className="pop__item"
                    onClick={() => setPrefs({ sort })}
                  >
                    <span className="check__box" aria-hidden>
                      {prefs.sort === sort && "✓"}
                    </span>
                    {sort}
                  </button>
                ))}
              </div>
            </Popover>
          </div>
        </div>
      </div>

      <div className="editorial__divider" />

      {empty ? (
        <EmptyState
          icon={ClipboardText}
          title={empty[0]}
          sub={empty[1]}
        />
      ) : (
        <>
          <div className="editorial__rows">
            {displayed.map((task) => (
              <article key={task.id} className="editorial-task">
                <div className="editorial-task__main">
                  <div className="editorial-task__top">
                    <div className="editorial-task__title">
                      <EditableTitle
                        task={task}
                        onToggle={onToggle}
                        onRename={(id, text) => onUpdate(id, { text })}
                      />
                    </div>

                    <div className="editorial-task__status">
                      <StatusPill status={task.status} />
                    </div>

                    <button
                      type="button"
                      className="icon-btn icon-btn--danger editorial-task__delete"
                      title="Delete task"
                      aria-label={`Delete task: ${task.text}`}
                      onClick={() => onDelete(task.id)}
                    >
                      <Trash size={17} />
                    </button>
                  </div>

                  <div className="editorial-task__meta">
                    <Assignee name={task.assignee} />
                    <span className="editorial-task__meta-divider" />
                    <InlineDate
                      task={task}
                      today={today}
                      onChange={(id, due) => onUpdate(id, { due })}
                    />
                  </div>
                </div>
              </article>
            ))}
          </div>

          <div className="editorial__footer">
            <span>
              Showing {displayed.length} of {visible.length} tasks
            </span>

            {visible.length > limit && (
              <button
                type="button"
                className="editorial__more"
                onClick={() => setLimit((current) => current + PAGE)}
              >
                Show more
                <span aria-hidden>→</span>
              </button>
            )}
          </div>
        </>
      )}
    </section>
  );
}