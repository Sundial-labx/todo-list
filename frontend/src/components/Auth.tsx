import { TaskMark } from "./TaskMark";
import { useRef, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeSlash,
  LockKey,
  EnvelopeSimple,
  CheckCircle,
} from "@phosphor-icons/react";
import { useAuth } from "../auth/AuthContext";
import { ApiError, errorMessage } from "../lib/api";

type AuthMode = "login" | "signup" | "forgot";
type Field = "username" | "password";

interface Problem {
  message: string;
  field?: Field;
}

// Same limits as the backend (security.py). The server stays the authority: these only save a
// round trip for obvious mistakes, and its own messages are shown for everything else.
const USERNAME_MIN = 3;
const USERNAME_MAX = 64;
const PASSWORD_MIN = 8;
const PASSWORD_MAX = 128;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function check(mode: AuthMode, identifier: string, password: string): Problem | null {
  if (mode === "forgot") {
    return EMAIL_PATTERN.test(identifier)
      ? null
      : { message: "Please enter a valid email address.", field: "username" };
  }

  if (!identifier) {
    return { message: "Please enter your email or username.", field: "username" };
  }

  if (mode === "signup") {
    if (identifier.length < USERNAME_MIN || identifier.length > USERNAME_MAX) {
      return {
        message: `Your email or username must be ${USERNAME_MIN}-${USERNAME_MAX} characters.`,
        field: "username",
      };
    }
    if (password.length < PASSWORD_MIN) {
      return {
        message: `Your password must be at least ${PASSWORD_MIN} characters.`,
        field: "password",
      };
    }
  } else if (!password) {
    return { message: "Please enter your password.", field: "password" };
  }

  if (password.length > PASSWORD_MAX) {
    return { message: `Passwords can be at most ${PASSWORD_MAX} characters.`, field: "password" };
  }
  return null;
}

function fieldOf(err: unknown): Field | undefined {
  if (err instanceof ApiError && (err.field === "username" || err.field === "password")) {
    return err.field;
  }
  return undefined;
}

export function Auth() {
  const { signIn, signUp, error: sessionNotice, clearError } = useAuth();

  const [mode, setMode] = useState<AuthMode>("login");
  const [showPassword, setShowPassword] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);

  const resetFeedback = () => {
    setProblem(null);
    setSubmitted(false);
    clearError();
  };

  const changeMode = (nextMode: AuthMode) => {
    setMode(nextMode);
    resetFeedback();
  };

  const fail = (next: Problem) => {
    setProblem(next);
    (next.field === "password" ? passwordRef : emailRef).current?.focus();
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    resetFeedback();

    const identifier = email.trim();
    const invalid = check(mode, identifier, password);
    if (invalid) {
      fail(invalid);
      return;
    }

    if (mode === "forgot") {
      // Password reset by email is not built on the backend yet, so nothing is sent.
      setSubmitted(true);
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "login") await signIn(identifier, password);
      else await signUp(identifier, password);
      // Success: the auth context now holds the user and the app swaps this screen for the workspace.
    } catch (err) {
      fail({ message: errorMessage(err), field: fieldOf(err) });
      setSubmitting(false);
    }
  };

  const isLogin = mode === "login";
  const isSignup = mode === "signup";
  const isForgot = mode === "forgot";
  const message = problem?.message ?? null;

  return (
    <main className="auth-page">
      <section className="auth-layout">
        <div className="auth-panel">
          <div className="auth-brand">
  <TaskMark size={38} />
  <span>Task Manager</span>
</div>

          <div className="auth-content">
            {submitted ? (
              <div className="auth-success">
                <div className="auth-success__icon">
                  <CheckCircle size={34} weight="duotone" />
                </div>

                <span className="auth-eyebrow">REQUEST RECEIVED</span>

                <h1>Reset isn&apos;t available yet.</h1>

                <p>
                  Password reset by email hasn&apos;t been set up, so no message was sent.
                  Please contact whoever manages this workspace to get back in.
                </p>

                <button
                  className="auth-primary-btn"
                  type="button"
                  onClick={() => changeMode("login")}
                >
                  Back to login
                  <ArrowRight size={18} />
                </button>
              </div>
            ) : (
              <>
                {isForgot && (
                  <button
                    type="button"
                    className="auth-back-btn"
                    onClick={() => changeMode("login")}
                  >
                    <ArrowLeft size={17} />
                    Back to login
                  </button>
                )}

                <div className="auth-heading">
                  <span className="auth-eyebrow">
                    {isLogin
                      ? "WELCOME BACK"
                      : isSignup
                        ? "GET STARTED"
                        : "ACCOUNT RECOVERY"}
                  </span>

                  <h1>
                    {isLogin
                      ? "Good to see you."
                      : isSignup
                        ? "Create your account."
                        : "Forgot your password?"}
                  </h1>

                  <p>
                    {isLogin
                      ? "Sign in to pick up where you left off."
                      : isSignup
                        ? "Set up your workspace and get things moving."
                        : "Enter your email and we'll help you get back in."}
                  </p>
                </div>

                <form className="auth-form" onSubmit={handleSubmit} noValidate>
                  <label className="auth-field">
                    <span>{isForgot ? "Email address" : "Email or username"}</span>
                    <div className="auth-input-wrap">
                      <EnvelopeSimple size={19} />
                      <input
                        ref={emailRef}
                        type={isForgot ? "email" : "text"}
                        placeholder={isForgot ? "you@example.com" : "Email or username"}
                        value={email}
                        onChange={(event) => setEmail(event.target.value)}
                        autoComplete="username"
                        autoCapitalize="none"
                        autoCorrect="off"
                        spellCheck={false}
                        maxLength={256}
                        disabled={submitting}
                        aria-invalid={problem?.field === "username"}
                        aria-describedby={message ? "auth-message" : undefined}
                      />
                    </div>
                  </label>

                  {!isForgot && (
                    <label className="auth-field">
                      <span>Password</span>
                      <div className="auth-input-wrap">
                        <LockKey size={19} />
                        <input
                          ref={passwordRef}
                          type={showPassword ? "text" : "password"}
                          placeholder="Enter your password"
                          value={password}
                          onChange={(event) => setPassword(event.target.value)}
                          autoComplete={
                            isLogin ? "current-password" : "new-password"
                          }
                          maxLength={1024}
                          disabled={submitting}
                          aria-invalid={problem?.field === "password"}
                          aria-describedby={message ? "auth-message" : undefined}
                        />
                        <button
                          type="button"
                          className="auth-password-toggle"
                          aria-label={
                            showPassword ? "Hide password" : "Show password"
                          }
                          onClick={() => setShowPassword((value) => !value)}
                        >
                          {showPassword ? (
                            <EyeSlash size={19} />
                          ) : (
                            <Eye size={19} />
                          )}
                        </button>
                      </div>
                    </label>
                  )}

                  {isLogin && (
                    <div className="auth-form-meta">
                      <label className="auth-remember">
                        <input type="checkbox" />
                        <span>Remember me</span>
                      </label>

                      <button
                        type="button"
                        className="auth-text-btn"
                        onClick={() => changeMode("forgot")}
                      >
                        Forgot password?
                      </button>
                    </div>
                  )}

                  {message ? (
                    <p className="auth-error" id="auth-message" role="alert">
                      {message}
                    </p>
                  ) : sessionNotice ? (
                    <p className="auth-error" id="auth-message" role="status">
                      {sessionNotice}
                    </p>
                  ) : null}

                  <button className="auth-primary-btn" type="submit" disabled={submitting}>
                    {submitting
                      ? isLogin
                        ? "Signing in…"
                        : "Creating account…"
                      : isLogin
                        ? "Sign in"
                        : isSignup
                          ? "Create account"
                          : "Send reset instructions"}
                    <ArrowRight size={18} />
                  </button>
                </form>

                {!isForgot && (
                  <p className="auth-switch">
                    {isLogin
                      ? "Don't have an account?"
                      : "Already have an account?"}{" "}
                    <button
                      type="button"
                      className="auth-text-btn"
                      disabled={submitting}
                      onClick={() => changeMode(isLogin ? "signup" : "login")}
                    >
                      {isLogin ? "Create account" : "Sign in"}
                    </button>
                  </p>
                )}
              </>
            )}
          </div>

          <footer className="auth-footer">
            <span>© {new Date().getFullYear()} Task Manager</span>
            <span>Built for better focus.</span>
          </footer>
        </div>

        <aside className="auth-visual">
          <div className="auth-visual__glow" />

          <div className="auth-visual__content">
            <span className="auth-visual__eyebrow">
              CLARITY IN EVERY TASK
            </span>

            <h2>
              Make room
              <br />
              for <span>meaningful</span>
              <br />
              work.
            </h2>

            <p>
              Bring your tasks, plans and priorities together. Spend less time
              managing work and more time moving it forward.
            </p>

            <div className="auth-visual__preview">
              <div className="auth-preview__top">
                <span>YOUR WORKSPACE</span>
                <span className="auth-preview__dot" />
              </div>

              <div className="auth-preview__title">
                Today's priorities
              </div>

              <div className="auth-preview__task">
                <span className="auth-preview__check">
                  <CheckCircle size={17} weight="fill" />
                </span>
                <span>Review project progress</span>
                <span className="auth-preview__tag">DONE</span>
              </div>

              <div className="auth-preview__task">
                <span className="auth-preview__empty" />
                <span>Prepare weekly priorities</span>
                <span className="auth-preview__tag auth-preview__tag--active">
                  IN PROGRESS
                </span>
              </div>

              <div className="auth-preview__task">
                <span className="auth-preview__empty" />
                <span>Plan next sprint</span>
                <span className="auth-preview__tag">UP NEXT</span>
              </div>
            </div>
          </div>

          <div className="auth-visual__bottom">
            <span>PLAN WITH PURPOSE.</span>
            <span>EXECUTE WITH CLARITY.</span>
          </div>
        </aside>
      </section>
    </main>
  );
}