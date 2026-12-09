import { TaskMark } from "./TaskMark";
import { useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeSlash,
  LockKey,
  EnvelopeSimple,
  User,
  CheckCircle,
} from "@phosphor-icons/react";

type AuthMode = "login" | "signup" | "forgot";

export function Auth({
  onContinue,
}: {
  onContinue: () => void;
}) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [showPassword, setShowPassword] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [submitted, setSubmitted] = useState(false);

  const resetFeedback = () => {
    setMessage("");
    setSubmitted(false);
  };

  const changeMode = (nextMode: AuthMode) => {
    setMode(nextMode);
    resetFeedback();
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    resetFeedback();

    if (mode === "signup" && name.trim().length < 2) {
      setMessage("Please enter your full name.");
      return;
    }

    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setMessage("Please enter a valid email address.");
      return;
    }

    if (mode !== "forgot" && password.length < 8) {
      setMessage("Your password must be at least 8 characters.");
      return;
    }

    // Frontend preview only. Backend authentication will be integrated separately.
    setSubmitted(true);
  };

  const isLogin = mode === "login";
  const isSignup = mode === "signup";
  const isForgot = mode === "forgot";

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

                <h1>
                  {isForgot
                    ? "Check your inbox."
                    : isSignup
                      ? "You're on your way."
                      : "Looking good."}
                </h1>

                <p>
                  {isForgot
                    ? "Password reset will be available once authentication is connected."
                    : "The authentication interface is ready. Account access will be enabled when the backend integration is complete."}
                </p>

                <button
  className="auth-primary-btn"
  type="button"
  onClick={() => {
    if (isForgot) {
      changeMode("login");
    } else {
      onContinue();
    }
  }}
>
  {isForgot ? "Back to login" : "Continue to workspace"}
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
                  {isSignup && (
                    <label className="auth-field">
                      <span>Full name</span>
                      <div className="auth-input-wrap">
                        <User size={19} />
                        <input
                          type="text"
                          placeholder="Enter your full name"
                          value={name}
                          onChange={(event) => setName(event.target.value)}
                          autoComplete="name"
                        />
                      </div>
                    </label>
                  )}

                  <label className="auth-field">
                    <span>Email address</span>
                    <div className="auth-input-wrap">
                      <EnvelopeSimple size={19} />
                      <input
                        type="email"
                        placeholder="you@example.com"
                        value={email}
                        onChange={(event) => setEmail(event.target.value)}
                        autoComplete="email"
                      />
                    </div>
                  </label>

                  {!isForgot && (
                    <label className="auth-field">
                      <span>Password</span>
                      <div className="auth-input-wrap">
                        <LockKey size={19} />
                        <input
                          type={showPassword ? "text" : "password"}
                          placeholder="Enter your password"
                          value={password}
                          onChange={(event) => setPassword(event.target.value)}
                          autoComplete={
                            isLogin ? "current-password" : "new-password"
                          }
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

                  {message && (
                    <p className="auth-error" role="alert">
                      {message}
                    </p>
                  )}

                  <button className="auth-primary-btn" type="submit">
                    {isLogin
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
