import { CalendarCheck, CaretRight } from "@phosphor-icons/react";
import { formatDue, longDate, scheduleItems } from "../lib/dates";
import { SCHEDULE_FILTERS, STATUS_LABEL } from "../types";
import type { Prefs, Tab, Task } from "../types";
import { EmptyState, Segmented, TaskCheck } from "./ui";

interface Props {
  tasks: Task[];
  today: string;
  prefs: Prefs;
  setPrefs: (patch: Partial<Prefs>) => void;
  onToggle: (id: number, done: boolean) => void;
  onGoTo: (tab: Tab) => void;
}

export function Schedule({
  tasks,
  today,
  prefs,
  setPrefs,
  onToggle,
  onGoTo,
}: Props) {
  const { items, hidden } = scheduleItems(tasks, today, prefs.sched);

  const overdueCount = items.filter(
    (task) => !task.done && task.due !== null && task.due < today
  ).length;

  return (
    <aside
      className="card schedule schedule--cards"
      aria-label="Today's schedule"
    >
      <div className="schedule-cards__header">
        <div className="schedule-cards__heading">
          <span className="schedule-cards__icon">
            <CalendarCheck size={20} weight="duotone" />
          </span>

          <div>
            <h2>Today's schedule</h2>
            <p>{longDate(today)}</p>
          </div>
        </div>
      </div>

      <div className="schedule-cards__summary">
        <div>
          <div className="schedule-cards__count">{items.length}</div>
          <div className="schedule-cards__summary-label">
            Tasks in your schedule
          </div>
        </div>

        <div className="schedule-cards__summary-details">
          {overdueCount > 0 && (
            <span className="schedule-cards__overdue-count">
              {overdueCount} overdue
            </span>
          )}
          <span>
            {items.length - overdueCount} other{" "}
            {items.length - overdueCount === 1 ? "task" : "tasks"}
          </span>
        </div>
      </div>

      <div className="schedule-cards__filter">
        <Segmented
          label="Show"
          options={SCHEDULE_FILTERS}
          value={prefs.sched}
          onChange={(sched) => setPrefs({ sched })}
        />
      </div>

      {items.length === 0 ? (
        <div className="schedule-cards__empty">
          <EmptyState
            icon={CalendarCheck}
            title="Nothing scheduled"
            sub="Tasks due today will appear here."
          />
        </div>
      ) : (
        <div className="schedule-cards__items">
          {items.map((task) => {
            const overdue =
              !task.done && task.due !== null && task.due < today;

            const dueToday =
              !task.done && task.due !== null && task.due === today;

            const completed = task.done;

            const badgeLabel = completed
              ? "Completed"
              : overdue
                ? "Overdue"
                : dueToday
                  ? "Due today"
                  : "Upcoming";

            const dueLabel =
              task.due === null
                ? STATUS_LABEL[task.status]
                : overdue
                  ? `Past due · ${formatDue(task.due)}`
                  : dueToday
                    ? "Today"
                    : formatDue(task.due);

            return (
              <article
                key={task.id}
                className={`schedule-task-card${
                  overdue ? " schedule-task-card--overdue" : ""
                }${completed ? " schedule-task-card--done" : ""}`}
              >
                <div className="schedule-task-card__top">
                  <span
                    className={`schedule-task-card__badge schedule-task-card__badge--${
                      completed
                        ? "completed"
                        : overdue
                          ? "overdue"
                          : dueToday
                            ? "today"
                            : "upcoming"
                    }`}
                  >
                    {badgeLabel}
                  </span>

                  <div className="schedule-task-card__check">
                    <TaskCheck
                      checked={task.done}
                      label={task.text}
                      hideLabel
                      onChange={(done) => onToggle(task.id, done)}
                    />
                  </div>
                </div>

                <div className="schedule-task-card__name">
                  {task.text}
                </div>

                <div className="schedule-task-card__bottom">
                  <span className="schedule-task-card__assignee">
                    {task.assignee || "Unassigned"}
                  </span>
                  <span
                    className={`schedule-task-card__due${
                      overdue ? " schedule-task-card__due--overdue" : ""
                    }`}
                  >
                    {dueLabel}
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {hidden > 0 && (
        <div className="schedule-cards__hidden">
          +{hidden} more {hidden === 1 ? "task" : "tasks"}
        </div>
      )}

      <button
        type="button"
        className="schedule-cards__view-all"
        onClick={() => onGoTo("List")}
      >
        View all tasks
        <CaretRight size={16} aria-hidden />
      </button>
    </aside>
  );
}