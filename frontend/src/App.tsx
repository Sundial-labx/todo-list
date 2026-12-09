
import { useState } from "react";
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
export default function App() {
  const [showWorkspace, setShowWorkspace] = useState(false);

  if (!showWorkspace) {
    return (
      <Auth
        onContinue={() => setShowWorkspace(true)}
      />
    );
  }

  return <Workspace />;
}