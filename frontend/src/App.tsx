
import { useState } from "react";
import { Files, WifiSlash } from "@phosphor-icons/react";
import { Board } from "./components/Board";
import { Header } from "./components/Header";
import { ListView } from "./components/ListView";
import { OverviewTable } from "./components/OverviewTable";
import { Schedule } from "./components/Schedule";
import { StatCards } from "./components/StatCards";
import { Timeline } from "./components/Timeline";
import { EmptyState, LoadingSkeleton, Section, Segmented } from "./components/ui";
import { usePrefs } from "./hooks/usePrefs";
import { useStats, useTaskActions, useTasks } from "./hooks/useTasks";
import { useToday } from "./hooks/useToday";
import { TABS } from "./types";
import type { StatusId, View } from "./types";

export default function App() {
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

  const drill = (statuses: StatusId[], view: View) => setPrefs({ statuses, view });

  let body;
  if (tasksQuery.isError) {
    body = (
      <div className="banner" role="alert">
        <WifiSlash size={22} aria-hidden />
        <span>Your tasks can&apos;t be loaded right now. {tasksQuery.error.message}</span>
        <button type="button" className="btn" onClick={() => void tasksQuery.refetch()}>
          Try again
        </button>
      </div>
    );
  } else if (!tasks || !stats) {
    body = <LoadingSkeleton />;
  } else if (prefs.tab === "Overview") {
    body = (
      <div className="stack view-enter">
        <Section title="Task Overview" count={stats.total} />
        <StatCards stats={stats} onDrill={drill} />
        <div className="overview-grid">
          <OverviewTable
            tasks={tasks}
            today={today}
            query={query}
            prefs={prefs}
            setPrefs={setPrefs}
            onToggle={actions.toggle}
            onDelete={actions.remove}
          />
          <Schedule
            tasks={tasks}
            today={today}
            prefs={prefs}
            setPrefs={setPrefs}
            onToggle={actions.toggle}
            onGoTo={(tab) => setPrefs({ tab })}
          />
        </div>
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
    body = <Board tasks={tasks} today={today} query={query} onStatus={actions.setStatus} />;
  } else if (prefs.tab === "Timeline") {
    body = <Timeline tasks={tasks} today={today} query={query} onToggle={actions.toggle} />;
  } else {
    body = <EmptyState icon={Files} title="No files yet" sub="File attachments aren't supported yet." />;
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
        <Segmented label="Section" options={TABS} value={prefs.tab} onChange={(tab) => setPrefs({ tab })} />
        {body}
      </div>
    </main>
  );
}
