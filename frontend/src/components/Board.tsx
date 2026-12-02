
import { CaretLeft, CaretRight } from "@phosphor-icons/react";
import { filterTasks } from "../lib/filter";
import { STATUS_ORDER } from "../types";
import type { StatusId, Task } from "../types";
import { Assignee, DueBadge, StatusPill } from "./ui";

interface Props {
  tasks: Task[];
  today: string;
  query: string;
  onStatus: (id: number, status: StatusId) => void;
}

export function Board({ tasks, today, query, onStatus }: Props) {
  const visible = filterTasks(tasks, { query });

  return (
    <div className="board board--redesigned view-enter">
      {STATUS_ORDER.map((status, col) => {
        const items = visible
          .filter((t) => t.status === status)
          .sort(
            (a, b) =>
              (a.due ?? "9999-99-99").localeCompare(
                b.due ?? "9999-99-99"
              ) || a.id - b.id
          );

        return (
          <section
            key={status}
            className="board__col"
            aria-label={status}
          >
            <div className="board__head">
              <div className="board__heading">
                <StatusPill status={status} />
                <span className="board__count">{items.length}</span>
              </div>
              <span className="board__column-label">
                {items.length === 1 ? "task" : "tasks"}
              </span>
            </div>

            <div className="board__cards">
              {items.length === 0 && (
                <div className="board__empty">
                  <span className="board__empty-mark" />
                  <span>No tasks in this stage</span>
                </div>
              )}

              {items.map((t) => (
                <article key={t.id} className="card kcard">
                  <div className="kcard__content">
                    <div className="kcard__name">{t.text}</div>

                    <div className="kcard__meta">
                      <Assignee name={t.assignee} />
                      <DueBadge task={t} today={today} />
                    </div>
                  </div>

                  <div className="kcard__footer">
                    <span className="kcard__move-label">
                      Move task
                    </span>

                    <div className="kcard__actions">
                      <button
                        type="button"
                        className="icon-btn"
                        title="Move left"
                        aria-label={`Move left: ${t.text}`}
                        disabled={col === 0}
                        onClick={() =>
                          onStatus(t.id, STATUS_ORDER[col - 1])
                        }
                      >
                        <CaretLeft size={17} />
                      </button>

                      <button
                        type="button"
                        className="icon-btn"
                        title="Move right"
                        aria-label={`Move right: ${t.text}`}
                        disabled={col === STATUS_ORDER.length - 1}
                        onClick={() =>
                          onStatus(t.id, STATUS_ORDER[col + 1])
                        }
                      >
                        <CaretRight size={17} />
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
