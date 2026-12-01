import { useEffect, useState } from "react";
import { ArrowsDownUp, FunnelSimple, Trash } from "@phosphor-icons/react";
import { filterTasks, sortTasks } from "../lib/filter";
import { SORTS, STATUS_LABEL, STATUS_ORDER, VIEWS } from "../types";
import type { Prefs, StatusId, Task } from "../types";
import { Assignee, DueBadge, EmptyState, Popover, Segmented, StatusPill, TaskCheck } from "./ui";
import { ClipboardText } from "@phosphor-icons/react";

const PAGE = 8;

interface Props {
  tasks: Task[];
  today: string;
  query: string;
  prefs: Prefs;
  setPrefs: (patch: Partial<Prefs>) => void;
  onToggle: (id: number, done: boolean) => void;
  onDelete: (id: number) => void;
}

export function OverviewTable({ tasks, today, query, prefs, setPrefs, onToggle, onDelete }: Props) {
  const [limit, setLimit] = useState(PAGE);
  // a new filter / sort / search starts from the first page again
  useEffect(() => setLimit(PAGE), [prefs.view, prefs.sort, prefs.statuses, query]);

  const visible = sortTasks(filterTasks(tasks, { view: prefs.view, query, statuses: prefs.statuses }), prefs.sort);

  const toggleStatus = (s: StatusId) =>
    setPrefs({ statuses: prefs.statuses.includes(s) ? prefs.statuses.filter((x) => x !== s) : [...prefs.statuses, s] });

  let empty: [string, string] | null = null;
  if (!visible.length) {
    if (!tasks.length) empty = ["No tasks yet", "Use Add to create your first task."];
    else if (query || prefs.statuses.length) empty = ["No matching tasks", "Try clearing the search or the status filter."];
    else if (prefs.view === "Active") empty = ["All caught up!", "Nothing left to do. Nice work."];
    else empty = ["Nothing completed yet", "Finish a task and it will show up here."];
  }

  return (
    <div className="card table">
      <div className="toolbar">
        <Segmented label="View" options={VIEWS} value={prefs.view} onChange={(view) => setPrefs({ view })} />
        <div className="toolbar__right">
          <Popover label="Filter" icon={FunnelSimple} badge={prefs.statuses.length}>
            <div role="group" aria-label="Filter by status">
              {STATUS_ORDER.map((s) => (
                <button
                  key={s}
                  type="button"
                  role="checkbox"
                  aria-checked={prefs.statuses.includes(s)}
                  className="pop__item"
                  onClick={() => toggleStatus(s)}
                >
                  <span className="check__box" aria-hidden>
                    {prefs.statuses.includes(s) && "✓"}
                  </span>
                  {STATUS_LABEL[s]}
                </button>
              ))}
            </div>
            {prefs.statuses.length > 0 && (
              <div className="pop__foot">
                <button type="button" className="pop__item" onClick={() => setPrefs({ statuses: [] })}>
                  Clear filter
                </button>
              </div>
            )}
          </Popover>
          <Popover label="Sort" icon={ArrowsDownUp}>
            <div role="radiogroup" aria-label="Sort by">
              {SORTS.map((s) => (
                <button
                  key={s}
                  type="button"
                  role="radio"
                  aria-checked={prefs.sort === s}
                  className="pop__item"
                  onClick={() => setPrefs({ sort: s })}
                >
                  <span className="check__box" aria-hidden>
                    {prefs.sort === s && "✓"}
                  </span>
                  {s}
                </button>
              ))}
            </div>
          </Popover>
        </div>
      </div>

      <div className="row row--head" aria-hidden>
        {["Task name", "Status", "Assignee", "Due date", ""].map((h, i) => (
          <div key={i} className="th">
            {h}
          </div>
        ))}
      </div>

      {empty ? (
        <EmptyState icon={ClipboardText} title={empty[0]} sub={empty[1]} />
      ) : (
        <>
          {visible.slice(0, limit).map((t) => (
            <div key={t.id} className="row">
              <TaskCheck checked={t.done} label={t.text} onChange={(done) => onToggle(t.id, done)} />
              <div>
                <StatusPill status={t.status} />
              </div>
              <Assignee name={t.assignee} />
              <DueBadge task={t} today={today} />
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
          {visible.length > limit && (
            <div className="more">
              <button type="button" className="btn" onClick={() => setLimit((l) => l + PAGE)}>
                Show more ({visible.length - limit} hidden)
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
