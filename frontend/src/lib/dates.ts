import type { ScheduleFilter, Task } from "../types";

const WEEK = 7;
const p2 = (n: number) => String(n).padStart(2, "0");

/** Local calendar date as YYYY-MM-DD (due dates are plain dates, so we never convert time zones). */
export function todayISO(d: Date = new Date()): string {
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
}

export function parseISODate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function addDays(iso: string, n: number): string {
  const d = parseISODate(iso);
  d.setDate(d.getDate() + n);
  return todayISO(d);
}

export function daysBetween(from: string, to: string): number {
  return Math.round((parseISODate(to).getTime() - parseISODate(from).getTime()) / 86_400_000);
}

/** dd/mm/yyyy, or an em dash when there is no date. */
export function formatDue(iso: string | null): string {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-");
  return `${d}/${m}/${y}`;
}

export function formatCreated(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function longDate(iso: string): string {
  return parseISODate(iso).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
}

export type DueState = "none" | "done" | "overdue" | "today" | "upcoming";

export function dueState(task: Pick<Task, "done" | "due">, today: string): DueState {
  if (task.done) return "done";
  if (!task.due) return "none";
  if (task.due < today) return "overdue";
  return task.due === today ? "today" : "upcoming";
}

/** A short human hint such as "2 days overdue" or "Tomorrow". */
export function dueHint(task: Pick<Task, "done" | "due">, today: string): string | null {
  const state = dueState(task, today);
  if (state === "none" || state === "done" || !task.due) return null;
  const diff = daysBetween(today, task.due);
  if (state === "today") return "Due today";
  if (state === "overdue") return `${-diff} day${diff === -1 ? "" : "s"} overdue`;
  return diff === 1 ? "Tomorrow" : `In ${diff} days`;
}

export function tasksLabel(count: number): string {
  return count === 1 ? "1 Task" : `${count} Tasks`;
}

/** Open tasks grouped for the timeline, in the order they need attention. */
export function groupByDue(tasks: Task[], today: string): { key: string; label: string; items: Task[] }[] {
  const weekAhead = addDays(today, WEEK);
  const groups = {
    overdue: [] as Task[],
    today: [] as Task[],
    week: [] as Task[],
    later: [] as Task[],
    none: [] as Task[],
  };
  const open = tasks
    .filter((t) => !t.done)
    .sort((a, b) => (a.due ?? "9999-99-99").localeCompare(b.due ?? "9999-99-99") || a.id - b.id);
  for (const t of open) {
    if (!t.due) groups.none.push(t);
    else if (t.due < today) groups.overdue.push(t);
    else if (t.due === today) groups.today.push(t);
    else if (t.due <= weekAhead) groups.week.push(t);
    else groups.later.push(t);
  }
  return [
    { key: "overdue", label: "Overdue", items: groups.overdue },
    { key: "today", label: "Today", items: groups.today },
    { key: "week", label: "Next 7 days", items: groups.week },
    { key: "later", label: "Later", items: groups.later },
    { key: "none", label: "No due date", items: groups.none },
  ].filter((g) => g.items.length > 0);
}

/** Overdue open tasks first, then everything due today. */
export function scheduleItems(
  tasks: Task[],
  today: string,
  show: ScheduleFilter,
  limit = 5,
): { items: Task[]; hidden: number } {
  const overdue = tasks
    .filter((t) => dueState(t, today) === "overdue")
    .sort((a, b) => (a.due ?? "").localeCompare(b.due ?? "") || a.id - b.id);
  const dueToday = tasks.filter((t) => t.due === today).sort((a, b) => a.id - b.id);
  let items = [...overdue, ...dueToday];
  if (show === "Open") items = items.filter((t) => !t.done);
  if (show === "Done") items = items.filter((t) => t.done);
  return { items: items.slice(0, limit), hidden: Math.max(0, items.length - limit) };
}
