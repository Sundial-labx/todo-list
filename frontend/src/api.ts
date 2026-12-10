import { request } from "./lib/api";
import type { NewTask, Stats, Task, TaskPatch } from "./types";


export { ApiError } from "./lib/api";

const BASE = import.meta.env.VITE_API_URL ?? "";

export const timeZone: string = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";

export const api = {
  list: () => request<Task[]>("/api/tasks"),
  stats: () => request<Stats>("/api/stats", { query: { tz: timeZone } }),
  create: (task: NewTask) => request<Task>("/api/tasks", { method: "POST", body: task }),
  update: (id: number, patch: TaskPatch) =>
    request<Task>(`/api/tasks/${id}`, { method: "PATCH", body: patch }),
  toggle: (id: number, done: boolean) =>
    request<Task>(`/api/tasks/${id}/toggle`, { method: "POST", body: { done } }),
  remove: (id: number) => request<Task>(`/api/tasks/${id}`, { method: "DELETE" }),
  clear: (scope: "completed" | "all") =>
    request<{ removed: number }>("/api/tasks", { method: "DELETE", query: { scope } }),
  exportUrl: `${BASE}/api/export.csv`,
};