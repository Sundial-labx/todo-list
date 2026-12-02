
import { CalendarBlank, Circle } from "@phosphor-icons/react";
import { dueHint, groupByDue } from "../lib/dates";
import { filterTasks } from "../lib/filter";
import type { Task } from "../types";
import {
  Assignee,
  DueBadge,
  EmptyState,
  StatusPill,
  TaskCheck,
} from "./ui";

interface Props {
  tasks: Task[];
  today: string;
  query: string;
  onToggle: (id: number, done: boolean) => void;
}

export function Timeline({ tasks, today, query, onToggle }: Props) {
  const groups = groupByDue(filterTasks(tasks, { query }), today);

  if (groups.length === 0) {
    return (
      <div className="timeline-empty view-enter">
        <EmptyState
          icon={CalendarBlank}
          title="Nothing coming up"
          sub="Open tasks will be grouped here by due date."
        />
      </div>
    );
  }

  return (
    <div className="timeline view-enter">
      <div className="timeline__intro">
        <div>
          <span className="timeline__eyebrow">PLAN AHEAD</span>
          <h2 className="timeline__title">Your timeline</h2>
          <p className="timeline__description">
            Stay on top of deadlines and see what's coming next.
          </p>
        </div>

        <div className="timeline__total">
          <CalendarBlank size={17} />
          <span>{groups.reduce((total, group) => total + group.items.length, 0)} tasks</span>
        </div>
      </div>

      <div className="timeline__groups">
        {groups.map((group, index) => (
          <section
            key={group.key}
            className={`timeline__group ${
              index === 0 ? "timeline__group--first" : ""
            }`}
            aria-label={group.label}
          >
            <div className="timeline__date">
              <div className="timeline__date-marker">
                <span className="timeline__date-label">
                  {group.label}
                </span>
                <span className="timeline__date-count">
                  {group.items.length}
                </span>
              </div>

              {index !== groups.length - 1 && (
                <div className="timeline__connector" />
              )}
            </div>

            <div className="timeline__content">
              <div className="timeline__group-heading">
                <h3>{group.label}</h3>
                <span>
                  {group.items.length}{" "}
                  {group.items.length === 1 ? "task" : "tasks"}
                </span>
              </div>

              <div className="timeline__tasks">
                {group.items.map((task) => {
                  const hint = dueHint(task, today);

                  return (
                    <article
                      key={task.id}
                      className={`timeline-task ${
                        task.done ? "timeline-task--done" : ""
                      }`}
                    >
                      <div className="timeline-task__main">
                        <div className="timeline-task__check">
                          <TaskCheck
                            checked={task.done}
                            label={task.text}
                            onChange={(done) =>
                              onToggle(task.id, done)
                            }
                          />
                        </div>

                        {hint && (
                          <div className="timeline-task__hint">
                            {hint}
                          </div>
                        )}
                      </div>

                      <div className="timeline-task__details">
                        <div className="timeline-task__assignee">
                          <Assignee name={task.assignee} />
                        </div>

                        <div className="timeline-task__status">
                          <StatusPill status={task.status} />
                        </div>

                        <div className="timeline-task__due">
                          <DueBadge task={task} today={today} />
                        </div>
                      </div>

                      <div className="timeline-task__mobile-indicator">
                        <Circle
                          size={7}
                          weight="fill"
                          aria-hidden
                        />
                      </div>
                    </article>
                  );
                })}
              </div>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
