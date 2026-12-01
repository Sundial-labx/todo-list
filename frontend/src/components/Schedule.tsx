import { CaretRight, CalendarCheck } from "@phosphor-icons/react";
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

export function Schedule({ tasks, today, prefs, setPrefs, onToggle, onGoTo }: Props) {
  const { items, hidden } = scheduleItems(tasks, today, prefs.sched);
  return (
    <aside className="card schedule" aria-label="Today's schedule">
      <div>
        <div className="schedule__title">Today&apos;s schedule</div>
        <div className="schedule__date">{longDate(today)}</div>
      </div>
      <Segmented label="Show" options={SCHEDULE_FILTERS} value={prefs.sched} onChange={(sched) => setPrefs({ sched })} />
      {items.length === 0 && (
        <EmptyState icon={CalendarCheck} title="Nothing scheduled" sub="Tasks due today will appear here." />
      )}
      {items.map((t) => {
        const overdue = !t.done && t.due !== null && t.due < today;
        return (
          <div key={t.id} className="sched-item">
            <div>
              <div className="sched-item__name">{t.text}</div>
              <div className={`sched-item__meta${overdue ? " sched-item__meta--overdue" : ""}`}>
                {overdue ? `Overdue · ${formatDue(t.due)}` : `Today · ${STATUS_LABEL[t.status]}`}
              </div>
            </div>
            <TaskCheck checked={t.done} label={t.text} hideLabel onChange={(done) => onToggle(t.id, done)} />
          </div>
        );
      })}
      {hidden > 0 && <span className="hint">+{hidden} more</span>}
      <button type="button" className="btn" onClick={() => onGoTo("List")}>
        View all tasks <CaretRight size={16} aria-hidden />
      </button>
    </aside>
  );
}
