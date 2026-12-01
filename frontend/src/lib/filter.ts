import { STATUS_ORDER } from "../types";
import type { Sort, StatusId, Task, View } from "../types";

export interface FilterOptions {
  view?: View;
  query?: string;
  statuses?: readonly StatusId[];
}

export function filterTasks(tasks: Task[], { view = "All tasks", query = "", statuses = [] }: FilterOptions = {}): Task[] {
  const q = query.trim().toLowerCase();
  return tasks.filter((t) => {
    if (view === "Active" && t.done) return false;
    if (view === "Done" && !t.done) return false;
    if (statuses.length && !statuses.includes(t.status)) return false;
    if (q && !t.text.toLowerCase().includes(q) && !t.assignee.toLowerCase().includes(q)) return false;
    return true;
  });
}

export function sortTasks(tasks: Task[], key: Sort = "Newest"): Task[] {
  const items = [...tasks];
  switch (key) {
    case "Due date": // soonest first, undated last
      return items.sort((a, b) => (a.due ?? "9999-99-99").localeCompare(b.due ?? "9999-99-99") || b.id - a.id);
    case "Name":
      return items.sort((a, b) => a.text.localeCompare(b.text, undefined, { sensitivity: "base" }) || a.id - b.id);
    case "Status":
      return items.sort((a, b) => STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status) || b.id - a.id);
    default:
      return items.sort((a, b) => b.created.localeCompare(a.created) || b.id - a.id);
  }
}
