/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiError, errorMessage, setUnauthorizedHandler } from "../lib/api";
import * as authApi from "../lib/authApi";
import type { User } from "../lib/authApi";

export interface AuthState {
  /** The signed-in user, or null. Meaningless while `loading` is true. */
  user: User | null;
  /** True until the first `/me` check has finished. */
  loading: boolean;
  /**
   * A session-level notice for the sign-in screen: "Your session has expired...", or that the
   * server could not be reached. Form errors (wrong password, name taken) are NOT stored here:
   * `signIn` / `signUp` throw them so the form can show them next to the right field.
   */
  error: string | null;
  clearError: () => void;
  /** Throws `ApiError` on failure (wrong credentials, lockout, validation). */
  signIn: (username: string, password: string) => Promise<User>;
  /** Creates the account and signs in. Throws `ApiError` on failure. */
  signUp: (username: string, password: string) => Promise<User>;
  signOut: () => Promise<void>;
  /** Signs out of every device. */
  signOutEverywhere: () => Promise<void>;
  /** Deletes the account (needs the password), then signs out locally. Throws on a wrong password. */
  deleteAccount: (password: string) => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({
  children,
  onSessionChange,
}: {
  children: ReactNode;
  /**
   * Called whenever the identity changes (sign-in, sign-up, sign-out, expired session).
   * Use it to wipe cached server data, so one user's tasks are never shown to the next:
   * `onSessionChange={() => queryClient.clear()}`.
   */
  onSessionChange?: () => void;
}) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // The api layer's 401 callback must see the latest user without re-registering on every change.
  const userRef = useRef<User | null>(null);
  const sessionChangeRef = useRef(onSessionChange);
  useEffect(() => {
    sessionChangeRef.current = onSessionChange;
  }, [onSessionChange]);

  const applyUser = useCallback((next: User | null) => {
    userRef.current = next;
    setUser(next);
  }, []);

  const notifySessionChange = useCallback(() => {
    sessionChangeRef.current?.();
  }, []);

  // Restore the session on page load. (Strict Mode runs this twice in development: the first
  // run is aborted by its cleanup and ignored.)
  useEffect(() => {
    const controller = new AbortController();
    authApi
      .me(controller.signal)
      .then((current) => {
        if (!controller.signal.aborted) applyUser(current);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        applyUser(null);
        // 401 just means "not signed in". Anything else (server down) is worth telling the user.
        if (!(err instanceof ApiError && err.status === 401)) setError(errorMessage(err));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [applyUser]);

  // Any protected request that comes back 401 means the session ended (expired, signed out
  // elsewhere, password changed on another device): drop to the sign-in screen.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (userRef.current === null) return;
      applyUser(null);
      setError("Your session has expired. Please sign in again.");
      notifySessionChange();
    });
    return () => setUnauthorizedHandler(null);
  }, [applyUser, notifySessionChange]);

  const clearError = useCallback(() => setError(null), []);

  const startSession = useCallback(
    (next: User) => {
      notifySessionChange(); // wipe the previous identity's cached data BEFORE the workspace mounts
      setError(null);
      applyUser(next);
      return next;
    },
    [applyUser, notifySessionChange],
  );

  const signIn = useCallback(
    async (username: string, password: string) => startSession(await authApi.login(username, password)),
    [startSession],
  );

  const signUp = useCallback(
    async (username: string, password: string) => startSession(await authApi.register(username, password)),
    [startSession],
  );

  const endSession = useCallback(() => {
    applyUser(null);
    notifySessionChange();
  }, [applyUser, notifySessionChange]);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout();
    } catch (err) {
      // Could not reach the server: sign out here anyway, but be honest that the cookie may live on.
      setError(
        err instanceof ApiError && err.isNetworkError
          ? "You were signed out here, but the server could not be reached. Sign out again once you're online."
          : null,
      );
    } finally {
      endSession();
    }
  }, [endSession]);

  const signOutEverywhere = useCallback(async () => {
    await authApi.logoutAll();
    endSession();
  }, [endSession]);

  const deleteAccount = useCallback(
    async (password: string) => {
      await authApi.deleteAccount(password);
      endSession();
    },
    [endSession],
  );

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      error,
      clearError,
      signIn,
      signUp,
      signOut,
      signOutEverywhere,
      deleteAccount,
    }),
    [user, loading, error, clearError, signIn, signUp, signOut, signOutEverywhere, deleteAccount],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>.");
  return ctx;
}