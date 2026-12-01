import { useEffect, useState } from "react";
import { todayISO } from "../lib/dates";

/** Today's local date, refreshed every minute so the UI flips at midnight without a reload. */
export function useToday(): string {
  const [today, setToday] = useState(todayISO());
  useEffect(() => {
    const id = window.setInterval(() => setToday((prev) => (todayISO() === prev ? prev : todayISO())), 60_000);
    return () => window.clearInterval(id);
  }, []);
  return today;
}
