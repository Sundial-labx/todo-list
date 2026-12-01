import { CalendarBlank } from "@phosphor-icons/react";
import { dueHint, groupByDue } from "../lib/dates";
import { filterTasks } from "../lib/filter";
import type { Task } from "../types";
import { Assignee, DueBadge, EmptyState, Section, StatusPill, TaskCheck } from "./ui";

interface Props {
  tasks: Task[];
  today: string;
  query: string;
  onToggle: (id: number, done: boolean) => void;
}

export function Timeline({ tasks, today, query, onToggle }: Props) {
  const groups = groupByDue(filterTasks(tasks, { query }), today);
  if (groups.length === 0) {
    return <EmptyState icon={CalendarBlank} title="Nothing coming up" sub="Open tasks will be grouped here by due date." />;
  }
  return (
    <div className="view-enter">
      {groups.map((g) => (
        <div key={g.key}>
          <Section title={g.label} count={g.items.length} />
          {g.items.map((t) => (
            <div key={t.id} className="row row--timeline">
              <div>
                <TaskCheck checked={t.done} label={t.text} onChange={(done) => onToggle(t.id, done)} />
                {dueHint(t, today) && <div className="meta">{dueHint(t, today)}</div>}
              </div>
              <div>
                <StatusPill status={t.status} />
              </div>
              <Assignee name={t.assignee} />
              <DueBadge task={t} today={today} />
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
