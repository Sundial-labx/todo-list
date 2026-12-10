
const BASE_URL: string = String(import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
const DEFAULT_TIMEOUT_MS = 15_000;

// ---------------------------------------------------------------------------
// Errors
// ---------------------------------------------------------------------------
export class ApiError extends Error {
  /** HTTP status, or 0 when the server could not be reached at all. */
  readonly status: number;
  /** Message safe to show to the user. */
  readonly detail: string;
  /** The form field the message is about, when the backend names one. */
  readonly field: string | undefined;
  /** Seconds to wait before retrying (429 only). */
  readonly retryAfter: number | undefined;

  constructor(status: number, detail: string, field?: string, retryAfter?: number) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.field = field;
    this.retryAfter = retryAfter;
  }

  get isNetworkError(): boolean {
    return this.status === 0;
  }
}

function formatWait(seconds: number): string {
  if (seconds < 60) return `${seconds} second${seconds === 1 ? "" : "s"}`;
  if (seconds < 3600) {
    const minutes = Math.ceil(seconds / 60);
    return `${minutes} minute${minutes === 1 ? "" : "s"}`;
  }
  const hours = Math.ceil(seconds / 3600);
  return `${hours} hour${hours === 1 ? "" : "s"}`;
}

/** A message for the UI from anything that was thrown. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 429 && err.retryAfter) {
      return `Too many attempts. Please wait ${formatWait(err.retryAfter)} and try again.`;
    }
    return err.detail;
  }
  if (err instanceof Error && err.message) return err.message;
  return "Something went wrong. Please try again.";
}

function fallbackDetail(status: number): string {
  if (status === 401) return "Please sign in.";
  if (status === 403) return "That request was blocked.";
  if (status === 404) return "That doesn't exist.";
  if (status === 413) return "That request is too large.";
  if (status === 422) return "That input isn't valid.";
  if (status === 429) return "Too many attempts. Try again later.";
  if (status >= 500) return "Something went wrong on our side. Please try again.";
  return "The request failed.";
}

function detailFrom(data: unknown, status: number): { detail: string; field?: string } {
  if (data && typeof data === "object") {
    const body = data as { detail?: unknown; field?: unknown };
    const field = typeof body.field === "string" ? body.field : undefined;
    if (typeof body.detail === "string" && body.detail) return { detail: body.detail, field };
    // FastAPI's own validation shape: { detail: [{ msg, loc }] }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0] as { msg?: unknown };
      if (typeof first?.msg === "string") return { detail: first.msg, field };
    }
  }
  return { detail: fallbackDetail(status) };
}

function parseRetryAfter(value: string | null): number | undefined {
  if (!value) return undefined;
  const seconds = Number.parseInt(value, 10);
  return Number.isFinite(seconds) && seconds > 0 ? seconds : undefined;
}

// ---------------------------------------------------------------------------
// "Signed out" signal
// ---------------------------------------------------------------------------
let onUnauthorized: (() => void) | null = null;

/** Registered by the auth provider. Called when a protected request comes back 401. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

// ---------------------------------------------------------------------------
// Requests
// ---------------------------------------------------------------------------
type QueryValue = string | number | boolean | null | undefined;
export type Query = Record<string, QueryValue | readonly QueryValue[]>;

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  /** Sent as JSON. */
  body?: unknown;
  /** Arrays repeat the key (`status=a&status=b`), which is what the backend expects. */
  query?: Query;
  signal?: AbortSignal;
  timeoutMs?: number;
  /**
   * A 401 here is an ordinary answer, not "your session ended" (login, register, /me, logout).
   * Without this, a 401 with no `field` signs the user out.
   */
  expectAuthFailure?: boolean;
}

function buildUrl(path: string, query?: Query): string {
  const url = `${BASE_URL}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    const values = (Array.isArray(value) ? value : [value]) as readonly QueryValue[];
    for (const item of values) {
      if (item !== null && item !== undefined && item !== "") params.append(key, String(item));
    }
  }
  const qs = params.toString();
  return qs ? `${url}${url.includes("?") ? "&" : "?"}${qs}` : url;
}

function handle<T>(response: Response, text: string, expectAuthFailure: boolean): T {
  let data: unknown = null;
  let parseFailed = false;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      parseFailed = true;
    }
  }

  if (response.ok) {
    if (response.status === 204 || !text) return undefined as T;
    if (parseFailed) throw new ApiError(response.status, "The server sent an unexpected response.");
    return data as T;
  }

  const { detail, field } = detailFrom(data, response.status);
  const error = new ApiError(
    response.status,
    detail,
    field,
    parseRetryAfter(response.headers.get("Retry-After")),
  );
  // A 401 that names a field is a wrong-password answer (e.g. "current password is incorrect"),
  // not an ended session, so it must not sign the user out.
  if (error.status === 401 && !field && !expectAuthFailure) onUnauthorized?.();
  throw error;
}

export async function request<T = void>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = "GET",
    body,
    query,
    signal,
    timeoutMs = DEFAULT_TIMEOUT_MS,
    expectAuthFailure = false,
  } = options;

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const forwardAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener("abort", forwardAbort, { once: true });
  }

  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";

  try {
    const response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "include",
      cache: "no-store",
      signal: controller.signal,
    });
    const text = await response.text();
    return handle<T>(response, text, expectAuthFailure);
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (signal?.aborted) throw err; // the caller cancelled: let the AbortError through
    throw new ApiError(
      0,
      timedOut
        ? "The server took too long to respond. Please try again."
        : "Can't reach the server. Check your connection and try again.",
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", forwardAbort);
  }
}

type ShortOptions = Omit<RequestOptions, "method" | "body">;

export const api = {
  get: <T>(path: string, options?: ShortOptions) => request<T>(path, { ...options, method: "GET" }),
  post: <T = void>(path: string, body?: unknown, options?: ShortOptions) =>
    request<T>(path, { ...options, method: "POST", body }),
  patch: <T>(path: string, body?: unknown, options?: ShortOptions) =>
    request<T>(path, { ...options, method: "PATCH", body }),
  delete: <T = void>(path: string, options?: ShortOptions) =>
    request<T>(path, { ...options, method: "DELETE" }),
};