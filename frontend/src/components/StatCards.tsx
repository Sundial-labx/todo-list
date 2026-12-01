import { DotsThreeVertical, Lightning, ListChecks, SpinnerGap, WarningCircle } from "@phosphor-icons/react";
import type { Icon } from "@phosphor-icons/react";
import { tasksLabel } from "../lib/dates";
import type { Stats, StatusId, View } from "../types";

interface Card {
  id: "total" | "completed" | "in_progress" | "in_review";
  label: string;
  description: string;
  icon: Icon;
  statuses: StatusId[];
  view: View;
}

const CARDS: Card[] = [
  { id: "total", label: "Total Tasks", description: "All tasks across your projects", icon: Lightning, statuses: [], view: "All tasks" },
  { id: "completed", label: "Completed", description: "Successfully finished and approved", icon: ListChecks, statuses: ["done"], view: "Done" },
  { id: "in_progress", label: "In Progress", description: "Tasks currently being worked on", icon: SpinnerGap, statuses: ["in_progress"], view: "All tasks" },
  { id: "in_review", label: "Pending Review", description: "Waiting for feedback or approval", icon: WarningCircle, statuses: ["in_review"], view: "All tasks" },
];

/** The small line under each card, derived from real data (no invented trends). */
function footer(id: Card["id"], s: Stats): string {
  switch (id) {
    case "total":
      return s.added_week ? `+${s.added_week} added this week` : "Nothing added this week";
    case "completed":
      return s.completed_week ? `+${s.completed_week} finished this week` : "None finished this week";
    case "in_progress":
      return s.progress_due_soon ? `${s.progress_due_soon} due in the next 7 days` : "None due in the next 7 days";
    default:
      return s.review_overdue ? `${s.review_overdue} overdue` : "None overdue";
  }
}

const value = (id: Card["id"], s: Stats) =>
  ({ total: s.total, completed: s.completed, in_progress: s.in_progress, in_review: s.in_review })[id];

export function StatCards({ stats, onDrill }: { stats: Stats; onDrill: (statuses: StatusId[], view: View) => void }) {
  return (
    <div className="stats">
      {CARDS.map((c, i) => (
        <div key={c.id} className="card stat view-enter" style={{ animationDelay: `${i * 40}ms` }}>
          <div className="stat__label">{c.label}</div>
          <div className="stat__value">{tasksLabel(value(c.id, stats))}</div>
          <div className="stat__desc">{c.description}</div>
          <div className="stat__foot">
            <c.icon size={18} aria-hidden />
            <span>{footer(c.id, stats)}</span>
          </div>
          <button
            type="button"
            className="icon-btn stat__drill"
            title={`Show ${c.label.toLowerCase()} in the table`}
            aria-label={`Show ${c.label} tasks`}
            onClick={() => onDrill(c.statuses, c.view)}
          >
            <DotsThreeVertical size={20} weight="bold" />
          </button>
        </div>
      ))}
    </div>
  );
}
