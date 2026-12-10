/** Typed calls to the backend's `/api/auth/*` endpoints. No state lives here (see AuthContext). */
import { api } from "./api";

/** Matches the backend's `{ id, username, created }`. `username` is an email or a plain username. */
export interface User {
  id: number;
  username: string;
  /** ISO timestamp (UTC), e.g. "2026-12-09T14:30:00". */
  created: string;
}

// Sign-in and sign-up answer 401/409/422 for ordinary reasons (wrong password, name taken), and
// /me answers 401 when nobody is signed in, so none of them may trigger the "session expired" path.
const EXPECTED = { expectAuthFailure: true } as const;

/** Creates the account and signs it in (the backend sets the session cookie). */
export const register = (username: string, password: string) =>
  api.post<User>("/api/auth/register", { username: username.trim(), password }, EXPECTED);

export const login = (username: string, password: string) =>
  api.post<User>("/api/auth/login", { username: username.trim(), password }, EXPECTED);

/** Always succeeds on the server; the cookie is cleared either way. */
export const logout = () => api.post("/api/auth/logout", undefined, EXPECTED);

/** The signed-in user, or an ApiError with status 401 when there is no valid session. */
export const me = (signal?: AbortSignal) => api.get<User>("/api/auth/me", { signal, ...EXPECTED });

/** Signs out every OTHER device; this browser stays signed in. */
export const changePassword = (currentPassword: string, newPassword: string) =>
  api.post("/api/auth/password", {
    current_password: currentPassword,
    new_password: newPassword,
  });

/** Signs out every device, including this one. */
export const logoutAll = () => api.post("/api/auth/logout-all");

/** Permanently deletes the account and all its data. Needs the password again. */
export const deleteAccount = (password: string) => api.post("/api/auth/delete-account", { password });