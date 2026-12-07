create table if not exists public.velocity_shared_workspace (
  id integer primary key check (id = 1),
  payload jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.velocity_shared_workspace enable row level security;
-- No anon/authenticated policies: the Streamlit server accesses this table
-- using its service-role key stored only in Streamlit Cloud Secrets.
create or replace function public.set_velocity_workspace_updated_at()
returns trigger language plpgsql as $$ begin new.updated_at = now(); return new; end; $$;
drop trigger if exists velocity_workspace_updated_at on public.velocity_shared_workspace;
create trigger velocity_workspace_updated_at before update on public.velocity_shared_workspace for each row execute function public.set_velocity_workspace_updated_at();
insert into public.velocity_shared_workspace (id, payload) values (1, '{}'::jsonb) on conflict (id) do nothing;
