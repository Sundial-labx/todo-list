
import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  Check,
  SquaresFour,
  ListBullets,
  Kanban,
  CalendarDots,
  Folder,
} from "@phosphor-icons/react";
import type { Icon } from "@phosphor-icons/react";
import { dueState, formatDue } from "../lib/dates";
import { STATUS_LABEL } from "../types";
import type { StatusId, Task } from "../types";

export function StatusPill({ status }: { status: StatusId }) {
  return (
    <span className={`pill pill--${status}`}>
      <span className="pill__dot" />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function DueBadge({
  task,
  today,
}: {
  task: Pick<Task, "done" | "due">;
  today: string;
}) {
  return (
    <span className={`due due--${dueState(task, today)}`}>
      {formatDue(task.due)}
    </span>
  );
}

export function Assignee({ name }: { name: string }) {
  return <span className="cell">{name || "—"}</span>;
}

export function TaskCheck({
  checked,
  label,
  hideLabel = false,
  onChange,
}: {
  checked: boolean;
  label: string;
  hideLabel?: boolean;
  onChange: (next: boolean) => void;
}) {
  return (
    <label className="check">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="check__box" aria-hidden>
        <Check size={12} weight="bold" />
      </span>
      {hideLabel ? (
        <span className="sr-only">Mark done: {label}</span>
      ) : (
        <span className="check__label">{label}</span>
      )}
    </label>
  );
}

export function EmptyState({
  icon: IconCmp,
  title,
  sub,
}: {
  icon: Icon;
  title: string;
  sub: string;
}) {
  return (
    <div className="empty">
      <IconCmp size={28} weight="duotone" aria-hidden />
      <div className="empty__title">{title}</div>
      <div className="empty__sub">{sub}</div>
    </div>
  );
}

const TAB_ICONS: Record<string, Icon> = {
  Overview: SquaresFour,
  List: ListBullets,
  Board: Kanban,
  Timeline: CalendarDots,
  Files: Folder,
};

export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly T[];
  value: T;
  onChange: (next: T) => void;
}) {
  return (
    <div className="seg" role="radiogroup" aria-label={label}>
      {options.map((opt) => {
        const TabIcon = TAB_ICONS[opt];

        return (
          <button
            key={opt}
            type="button"
            role="radio"
            aria-checked={opt === value}
            className="seg__opt"
            onClick={() => onChange(opt)}
          >
            {TabIcon && (
              <TabIcon size={16} weight="regular" aria-hidden />
            )}
            {opt}
          </button>
        );
      })}
    </div>
  );
}

export function Section({
  title,
  count,
}: {
  title: string;
  count?: number;
}) {
  return (
    <div className="section">
      {title}
      {count !== undefined && (
        <span className="section__count">({count})</span>
      )}
    </div>
  );
}

/** A small dropdown panel that closes on outside click or Escape. */
export function Popover({
  label,
  icon: IconCmp,
  badge,
  children,
}: {
  label: string;
  icon: Icon;
  badge?: number;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    const onDown = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };

    const onKey = (e: KeyboardEvent) =>
      e.key === "Escape" && setOpen(false);

    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);

    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="pop" ref={ref}>
      <button
        type="button"
        className="btn"
        aria-haspopup="true"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <IconCmp size={18} aria-hidden />
        {label}
        {badge ? <span className="badge">{badge}</span> : null}
      </button>

      {open && <div className="pop__body">{children}</div>}
    </div>
  );
}

export function LoadingSkeleton() {
  return (
    <div className="stack" aria-busy="true" aria-label="Loading tasks">
      <div className="stats">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="skeleton" style={{ height: 136 }} />
        ))}
      </div>
      <div className="skeleton" style={{ height: 320 }} />
    </div>
  );
}
