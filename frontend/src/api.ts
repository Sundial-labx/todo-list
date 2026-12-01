import type { NewTask, Stats, StatusId, Task } from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "";

export const timeZone: string = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the API running?", 0);
  }
  if (!res.ok) {
    let message = res.statusText || "Request failed";
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch {
      /* keep the status text */
    }
    throw new ApiError(message, res.status);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  list: () => request<Task[]>("/api/tasks"),
  stats: () => request<Stats>(`/api/stats?tz=${encodeURIComponent(timeZone)}`),
  create: (task: NewTask) => request<Task>("/api/tasks", json("POST", task)),
  update: (id: number, patch: Partial<{ text: string; assignee: string; due: string | null; status: StatusId }>) =>
    request<Task>(`/api/tasks/${id}`, json("PATCH", patch)),
  toggle: (id: number, done: boolean) => request<Task>(`/api/tasks/${id}/toggle`, json("POST", { done })),
  remove: (id: number) => request<Task>(`/api/tasks/${id}`, json("DELETE")),
  clear: (scope: "completed" | "all") => request<{ removed: number }>(`/api/tasks?scope=${scope}`, json("DELETE")),
  exportUrl: `${BASE}/api/export.csv`,
};
