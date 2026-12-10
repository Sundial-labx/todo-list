import type { Task } from "./types";

export interface User {
  id: number;
  username: string;
  created: string;
}

export interface TaskList {
  id: number;
  name: string;
  created: string;
  /** Items not yet done. */
  open_count: number;
  total_count: number;
}

/** A list item is an ordinary task that belongs to a list. */
export type ListItem = Task;

export const MAX_LIST_NAME = 60;