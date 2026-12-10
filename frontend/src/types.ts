export type StatusId = "todo" | "in_progress" | "in_review" | "done";

export const STATUS_ORDER: readonly StatusId[] = ["todo", "in_progress", "in_review", "done"];

export const STATUS_LABEL: Record<StatusId, string> = {
  todo: "To do",
  in_progress: "In Progress",
  in_review: "In Review",
  done: "Done",
};

export const MAX_TEXT = 200;
export const MAX_ASSIGNEE = 40;

export interface Task {
  id: number;
  text: string;
  status: StatusId;
  status_label: string;
  done: boolean;
  assignee: string;
  /** ISO date (YYYY-MM-DD) or null */
  due: string | null;
  created: string;
  completed_at: string | null;
  prev_status: StatusId;
}

export interface Stats {
  total: number;
  completed: number;
  remaining: number;
  todo: number;
  in_progress: number;
  in_review: number;
  pct: number;
  overdue: number;
  due_today: number;
  added_week: number;
  completed_week: number;
  progress_due_soon: number;
  review_overdue: number;
}

export interface NewTask {
  text: string;
  assignee: string;
  due: string | null;
  status: StatusId;
}

export const TABS = ["Overview", "List", "Board", "Timeline", "Files"] as const;
export const VIEWS = ["All tasks", "Active", "Done"] as const;
export const SORTS = ["Newest", "Due date", "Name", "Status"] as const;
export const SCHEDULE_FILTERS = ["All", "Open", "Done"] as const;

export type Tab = (typeof TABS)[number];
export type View = (typeof VIEWS)[number];
export type Sort = (typeof SORTS)[number];
export type ScheduleFilter = (typeof SCHEDULE_FILTERS)[number];

export interface Prefs {
  tab: Tab;
  view: View;
  sort: Sort;
  statuses: StatusId[];
  sched: ScheduleFilter;
}

export type TaskPatch = Partial<Pick<NewTask, "text" | "assignee" | "due" | "status">>;
