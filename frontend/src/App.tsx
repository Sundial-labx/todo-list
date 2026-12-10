import { useCallback, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Files, WifiSlash } from "@phosphor-icons/react";
import { Board } from "./components/Board";
import { Header } from "./components/Header";
import { ListView } from "./components/ListView";
import { OverviewTable } from "./components/OverviewTable";
import { Schedule } from "./components/Schedule";
import { StatCards } from "./components/StatCards";
import { Timeline } from "./components/Timeline";
import { EmptyState, LoadingSkeleton, Segmented } from "./components/ui";
import { usePrefs } from "./hooks/usePrefs";
import { useStats, useTaskActions, useTasks } from "./hooks/useTasks";
import { useToday } from "./hooks/useToday";
import { TABS } from "./types";
import type { StatusId, View } from "./types";
import { Auth } from "./components/Auth";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import "./styles/auth.css";

function Workspace() {
  const today = useToday();
  const [prefs, setPrefs] = usePrefs();
  const [showSearch, setShowSearch] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [query, setQuery] = useState("");

  const tasksQuery = useTasks();
  const statsQuery = useStats();
  const actions = useTaskActions();

  const tasks = tasksQuery.data;
  const stats = statsQuery.data;

  const drill = (statuses: StatusId[], view: View) =>
    setPrefs({ statuses, view });

  let body;

  if (tasksQuery.isError) {
    body = (
      <div className="banner" role="alert">
        <WifiSlash size={22} aria-hidden />
        <span>
          Your tasks can&apos;t be loaded right now.{" "}
          {tasksQuery.error.message}
        </span>
        <button
          type="button"
          className="btn"
          onClick={() => void tasksQuery.refetch()}
        >
          Try again
        </button>
      </div>
    );
  } else if (!tasks || !stats) {
    body = <LoadingSkeleton />;
  } else if (prefs.tab === "Overview") {
    body = (
      <div className="overview-page view-enter">
        <div className="overview-intro">
          <div>
            <span className="overview-intro__eyebrow">
              WORKSPACE
            </span>
            <h1 className="overview-intro__title">
              Overview
            </h1>
            <p className="overview-intro__description">
              Here's a snapshot of your tasks and what needs your attention.
            </p>
          </div>

          <div className="overview-intro__date">
            {today}
          </div>
        </div>

        <section className="overview-metrics" aria-label="Task statistics">
          <StatCards stats={stats} onDrill={drill} />
        </section>

        <section className="overview-workspace">
          <div className="overview-workspace__main">
            <OverviewTable
              tasks={tasks}
              today={today}
              query={query}
              prefs={prefs}
              setPrefs={setPrefs}
              onToggle={actions.toggle}
              onDelete={actions.remove}
              onUpdate={actions.update}
            />
          </div>

          <aside className="overview-workspace__side">
            <Schedule
              tasks={tasks}
              today={today}
              prefs={prefs}
              setPrefs={setPrefs}
              onToggle={actions.toggle}
              onGoTo={(tab) => setPrefs({ tab })}
            />
          </aside>
        </section>
      </div>
    );
  } else if (prefs.tab === "List") {
    body = (
      <ListView
        tasks={tasks}
        stats={stats}
        query={query}
        prefs={prefs}
        setPrefs={setPrefs}
        onToggle={actions.toggle}
        onStatus={actions.setStatus}
        onDelete={actions.remove}
        onClear={actions.clear}
        onUpdate={actions.update}
      />
    );
  } else if (prefs.tab === "Board") {
    body = (
      <Board
        tasks={tasks}
        today={today}
        query={query}
        onStatus={actions.setStatus}
      />
    );
  } else if (prefs.tab === "Timeline") {
    body = (
      <Timeline
        tasks={tasks}
        today={today}
        query={query}
        onToggle={actions.toggle}
      />
    );
  } else {
    body = (
      <EmptyState
        icon={Files}
        title="No files yet"
        sub="File attachments aren't supported yet."
      />
    );
  }

  return (
    <main className="page">
      <div className="shell">
        <Header
          showSearch={showSearch}
          showAdd={showAdd}
          query={query}
          creating={actions.creating}
          onToggleSearch={() => {
            setShowSearch((s) => !s);
            if (showSearch) setQuery("");
          }}
          onToggleAdd={() => setShowAdd((s) => !s)}
          onQuery={setQuery}
          onCreate={actions.create}
        />

        <nav className="app-navigation" aria-label="Main navigation">
          <Segmented
            label="Section"
            options={TABS}
            value={prefs.tab}
            onChange={(tab) => setPrefs({ tab })}
          />
        </nav>

        {body}
      </div>
    </main>
  );
}

/** Decides what to show: a loading screen while the session is checked, then sign-in or the app. */
function Gate() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <main className="page" aria-busy="true" aria-live="polite">
        <div className="shell">
          <LoadingSkeleton />
        </div>
      </main>
    );
  }

  // `key` makes React build a fresh Workspace for each user, so no local UI state (open search
  // box, typed query) from one account can carry over to the next.
  return user ? <Workspace key={user.id} /> : <Auth />;
}

export default function App() {
  const queryClient = useQueryClient();

  // Whenever the identity changes (sign-in, sign-up, sign-out, expired session) throw away every
  // cached server response, so one account's tasks can never appear for the next.
  const handleSessionChange = useCallback(() => queryClient.clear(), [queryClient]);

  return (
    <AuthProvider onSessionChange={handleSessionChange}>
      <Gate />
    </AuthProvider>
  );
}