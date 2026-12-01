import { useCallback, useState } from "react";
import { SCHEDULE_FILTERS, SORTS, STATUS_ORDER, TABS, VIEWS } from "../types";
import type { Prefs } from "../types";

const KEY = "premium-todo:prefs:v1";

const DEFAULTS: Prefs = {
  tab: "Overview",
  view: "All tasks",
  sort: "Newest",
  statuses: [],
  sched: "All",
};

function load(): Prefs {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return {
      tab: TABS.includes(raw.tab) ? raw.tab : DEFAULTS.tab,
      view: VIEWS.includes(raw.view) ? raw.view : DEFAULTS.view,
      sort: SORTS.includes(raw.sort) ? raw.sort : DEFAULTS.sort,
      sched: SCHEDULE_FILTERS.includes(raw.sched) ? raw.sched : DEFAULTS.sched,
      statuses: Array.isArray(raw.statuses) ? raw.statuses.filter((s: string) => STATUS_ORDER.includes(s as never)) : [],
    };
  } catch {
    return DEFAULTS;
  }
}

/** Remembers the tab, view, sort and filters between visits (like the Streamlit session prefs). */
export function usePrefs(): [Prefs, (patch: Partial<Prefs>) => void] {
  const [prefs, setPrefs] = useState<Prefs>(load);
  const update = useCallback((patch: Partial<Prefs>) => {
    setPrefs((prev) => {
      const next = { ...prev, ...patch };
      try {
        localStorage.setItem(KEY, JSON.stringify(next));
      } catch {
        /* private mode: keep going without persistence */
      }
      return next;
    });
  }, []);
  return [prefs, update];
}
