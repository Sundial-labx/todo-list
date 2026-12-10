import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useToast } from "../components/Toasts";
import { STATUS_LABEL } from "../types";
import type { NewTask, StatusId, Task, TaskPatch } from "../types";

export const keys = { tasks: ["tasks"] as const, stats: ["stats"] as const };

export function useTasks() {
  return useQuery({ queryKey: keys.tasks, queryFn: api.list });
}

export function useStats() {
  return useQuery({ queryKey: keys.stats, queryFn: api.stats, placeholderData: keepPreviousData });
}

// -- optimistic helpers: the UI updates instantly and rolls back if the server refuses ------------
function withStatus(task: Task, status: StatusId): Task {
  if (status === task.status) return task;
  const done = status === "done";
  return {
    ...task,
    status,
    status_label: STATUS_LABEL[status],
    done,
    prev_status: done ? task.status : task.prev_status,
    completed_at: done ? new Date().toISOString() : null,
  };
}

function withDone(task: Task, done: boolean): Task {
  if (done === task.done) return task;
  return withStatus(task, done ? "done" : task.prev_status !== "done" ? task.prev_status : "todo");
}

function withPatch(task: Task, patch: TaskPatch): Task {
  let next = patch.status !== undefined ? withStatus(task, patch.status) : task;
  if (patch.text !== undefined) next = { ...next, text: patch.text };
  if (patch.assignee !== undefined) next = { ...next, assignee: patch.assignee };
  if (patch.due !== undefined) next = { ...next, due: patch.due };
  return next;
}

interface MutationOptions<V, R> {
  fn: (vars: V) => Promise<R>;
  apply?: (tasks: Task[], vars: V) => Task[];
  success?: string | ((result: R) => string);
}

function useTaskMutation<V, R>({ fn, apply, success }: MutationOptions<V, R>) {
  const qc = useQueryClient();
  const { push } = useToast();
  return useMutation<R, Error, V, { prev?: Task[] }>({
    mutationFn: fn,
    onMutate: async (vars) => {
      if (!apply) return {};
      await qc.cancelQueries({ queryKey: keys.tasks });
      const prev = qc.getQueryData<Task[]>(keys.tasks);
      if (prev) qc.setQueryData(keys.tasks, apply(prev, vars));
      return { prev };
    },
    onError: (error, _vars, ctx) => {
      if (ctx?.prev) qc.setQueryData(keys.tasks, ctx.prev);
      push("error", error.message);
    },
    onSuccess: (result) => {
      if (success) push("success", typeof success === "function" ? success(result) : success);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: keys.tasks });
      void qc.invalidateQueries({ queryKey: keys.stats });
    },
  });
}

/** Every write the UI can make. Errors surface as toasts; the UI never crashes on a failed call. */
export function useTaskActions() {
  const create = useTaskMutation<NewTask, Task>({ fn: api.create, success: "Task added." });
  const toggle = useTaskMutation<{ id: number; done: boolean }, Task>({
    fn: ({ id, done }) => api.toggle(id, done),
    apply: (tasks, { id, done }) => tasks.map((t) => (t.id === id ? withDone(t, done) : t)),
  });
  const status = useTaskMutation<{ id: number; status: StatusId }, Task>({
    fn: ({ id, status }) => api.update(id, { status }),
    apply: (tasks, { id, status }) => tasks.map((t) => (t.id === id ? withStatus(t, status) : t)),
  });

  const update = useTaskMutation<{ id: number; patch: TaskPatch }, Task>({
  fn: ({ id, patch }) => api.update(id, patch),
  apply: (tasks, { id, patch }) => tasks.map((t) => (t.id === id ? withPatch(t, patch) : t)),
});

  const remove = useTaskMutation<number, Task>({
    fn: api.remove,
    apply: (tasks, id) => tasks.filter((t) => t.id !== id),
    success: "Task deleted.",
  });
  const clear = useTaskMutation<"completed" | "all", { removed: number }>({
    fn: api.clear,
    apply: (tasks, scope) => (scope === "all" ? [] : tasks.filter((t) => !t.done)),
    success: ({ removed }) => `Removed ${removed} task${removed === 1 ? "" : "s"}.`,
  });

  return {
    create: (task: NewTask) => create.mutateAsync(task),
    toggle: (id: number, done: boolean) => toggle.mutate({ id, done }),
    setStatus: (id: number, next: StatusId) => status.mutate({ id, status: next }),
    update: (id: number, patch: TaskPatch) => update.mutate({ id, patch }),
    remove: (id: number) => remove.mutate(id),
    clear: (scope: "completed" | "all") => clear.mutate(scope),
    creating: create.isPending,
  };
}
