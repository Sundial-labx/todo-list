

create table if not exists public.tasks (
  id           bigint generated always as identity primary key,
  text         text not null check (char_length(text) between 1 and 200),
  status       text not null default 'todo'
               check (status in ('todo', 'in_progress', 'in_review', 'done')),
  assignee     text not null default '',
  due          date,
  created      timestamp not null,
  completed_at timestamp,
  prev_status  text not null default 'todo'
);

create index if not exists idx_tasks_status on public.tasks (status);
create index if not exists idx_tasks_due on public.tasks (due);


alter table public.tasks enable row level security;