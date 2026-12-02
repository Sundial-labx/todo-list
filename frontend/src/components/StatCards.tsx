
import {
  ArrowUpRight,
  SquaresFour,
  CheckCircle,
  ClockCountdown,
  ClipboardText,
} from "@phosphor-icons/react";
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
  {
    id: "total",
    label: "Total Tasks",
    description: "All tasks across your projects",
    icon: SquaresFour,
    statuses: [],
    view: "All tasks",
  },
  {
    id: "completed",
    label: "Completed",
    description: "Successfully finished",
    icon: CheckCircle,
    statuses: ["done"],
    view: "Done",
  },
  {
    id: "in_progress",
    label: "In Progress",
    description: "Currently being worked on",
    icon: ClockCountdown,
    statuses: ["in_progress"],
    view: "All tasks",
  },
  {
    id: "in_review",
    label: "Pending Review",
    description: "Waiting for feedback or approval",
    icon: ClipboardText,
    statuses: ["in_review"],
    view: "All tasks",
  },
];

function footer(id: Card["id"], s: Stats): string {
  switch (id) {
    case "total":
      return s.added_week
        ? `+${s.added_week} added this week`
        : "Nothing added this week";

    case "completed":
      return s.completed_week
        ? `+${s.completed_week} finished this week`
        : "None finished this week";

    case "in_progress":
      return s.progress_due_soon
        ? `${s.progress_due_soon} due in the next 7 days`
        : "None due in the next 7 days";

    default:
      return s.review_overdue
        ? `${s.review_overdue} overdue`
        : "None overdue";
  }
}

const value = (id: Card["id"], s: Stats) =>
  ({
    total: s.total,
    completed: s.completed,
    in_progress: s.in_progress,
    in_review: s.in_review,
  })[id];

export function StatCards({
  stats,
  onDrill,
}: {
  stats: Stats;
  onDrill: (statuses: StatusId[], view: View) => void;
}) {
  return (
    <div className="stats stats--overview">
      {CARDS.map((card, index) => {
        const Icon = card.icon;

        return (
          <article
            key={card.id}
            className={`card stat stat--${card.id} view-enter`}
            style={{ animationDelay: `${index * 40}ms` }}
          >
            <div className="stat__top">
              <div className="stat__heading">
                <span className="stat__icon" aria-hidden="true">
                  <Icon size={19} weight="regular" />
                </span>
                <span className="stat__label">{card.label}</span>
              </div>

              <button
                type="button"
                className="icon-btn stat__drill"
                title={`View ${card.label.toLowerCase()}`}
                aria-label={`View ${card.label} tasks`}
                onClick={() => onDrill(card.statuses, card.view)}
              >
                <ArrowUpRight size={19} weight="bold" />
              </button>
            </div>

            <div className="stat__main">
              <div className="stat__value">
                {tasksLabel(value(card.id, stats))}
              </div>

              <p className="stat__desc">{card.description}</p>
            </div>

            <div className="stat__foot">
              <span className="stat__indicator" aria-hidden="true" />
              <span>{footer(card.id, stats)}</span>
            </div>
          </article>
        );
      })}
    </div>
  );
}
