-- NETSORA AI managed PostgreSQL schema (Supabase)
-- Apply through Supabase SQL editor or Supabase migrations.
create extension if not exists pgcrypto;

create type public.member_role as enum ('owner','admin','operator','viewer');
create type public.agent_status as enum ('pending','online','offline','revoked');
create type public.device_status as enum ('online','offline','unknown','degraded');
create type public.alert_severity as enum ('info','warning','critical');

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) between 2 and 120),
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now()
);

create table public.organization_members (
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role public.member_role not null default 'viewer',
  created_at timestamptz not null default now(),
  primary key (organization_id,user_id)
);

create table public.sites (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  name text not null,
  timezone text not null default 'Asia/Riyadh',
  location_label text,
  created_at timestamptz not null default now(),
  unique (organization_id,id)
);

create table public.agents (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  site_id uuid not null,
  name text not null,
  status public.agent_status not null default 'pending',
  enrollment_secret_hash text,
  last_seen_at timestamptz,
  agent_version text,
  capabilities jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  revoked_at timestamptz,
  foreign key (organization_id,site_id) references public.sites(organization_id,id) on delete cascade,
  unique (organization_id,id)
);

create table public.devices (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  site_id uuid not null,
  agent_id uuid,
  ip_address inet,
  mac_address macaddr,
  hostname text,
  vendor text,
  model text,
  device_type text,
  os_version text,
  status public.device_status not null default 'unknown',
  identity_confidence numeric(4,3) check (identity_confidence between 0 and 1),
  identity_evidence jsonb not null default '[]'::jsonb,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  metadata jsonb not null default '{}'::jsonb,
  foreign key (organization_id,site_id) references public.sites(organization_id,id) on delete cascade,
  foreign key (organization_id,agent_id) references public.agents(organization_id,id) on delete set null (agent_id)
);

create unique index devices_org_site_mac_idx on public.devices(organization_id,site_id,mac_address)
  where mac_address is not null;
create index devices_org_site_ip_idx on public.devices(organization_id,site_id,ip_address);
create index devices_last_seen_idx on public.devices(last_seen_at desc);

create table public.telemetry (
  id bigint generated always as identity primary key,
  organization_id uuid not null references public.organizations(id) on delete cascade,
  site_id uuid not null,
  agent_id uuid,
  device_id uuid,
  metric text not null check (length(metric) between 1 and 80),
  value double precision not null,
  unit text,
  observed_at timestamptz not null,
  labels jsonb not null default '{}'::jsonb,
  foreign key (organization_id,site_id) references public.sites(organization_id,id) on delete cascade,
  foreign key (organization_id,agent_id) references public.agents(organization_id,id) on delete set null (agent_id),
  foreign key (organization_id,device_id) references public.devices(organization_id,id) on delete set null (device_id)
);
create index telemetry_org_site_metric_time_idx on public.telemetry(organization_id,site_id,metric,observed_at desc);
create index telemetry_device_time_idx on public.telemetry(device_id,observed_at desc);

create table public.alerts (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  site_id uuid not null,
  device_id uuid,
  severity public.alert_severity not null,
  code text not null,
  title text not null,
  description text,
  evidence jsonb not null default '{}'::jsonb,
  status text not null default 'open' check (status in ('open','acknowledged','resolved')),
  created_at timestamptz not null default now(),
  acknowledged_by uuid references auth.users(id),
  acknowledged_at timestamptz,
  resolved_at timestamptz,
  foreign key (organization_id,site_id) references public.sites(organization_id,id) on delete cascade,
  foreign key (organization_id,device_id) references public.devices(organization_id,id) on delete set null
);
create index alerts_org_open_idx on public.alerts(organization_id,created_at desc) where status <> 'resolved';

create table public.diagnostic_reports (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  site_id uuid not null,
  agent_id uuid,
  engine_version text,
  mode text not null default 'local_rules_advisory',
  summary text,
  findings jsonb not null default '[]'::jsonb,
  evidence_count integer not null default 0 check (evidence_count >= 0),
  created_at timestamptz not null default now(),
  foreign key (organization_id,site_id) references public.sites(organization_id,id) on delete cascade,
  foreign key (organization_id,agent_id) references public.agents(organization_id,id) on delete set null
);

create table public.audit_log (
  id bigint generated always as identity primary key,
  organization_id uuid not null references public.organizations(id) on delete cascade,
  actor_user_id uuid references auth.users(id),
  actor_agent_id uuid,
  action text not null,
  target_type text,
  target_id text,
  outcome text not null default 'recorded',
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  foreign key (organization_id,actor_agent_id) references public.agents(organization_id,id) on delete set null (actor_agent_id)
);
create index audit_org_time_idx on public.audit_log(organization_id,created_at desc);


-- Automatically grant the creator ownership of a newly created organization.
create or replace function public.bootstrap_organization_owner()
returns trigger language plpgsql security definer
set search_path = public
as $
begin
  insert into public.organization_members(organization_id,user_id,role)
  values (new.id,new.created_by,'owner')
  on conflict (organization_id,user_id) do nothing;
  return new;
end;
$;
create trigger organizations_bootstrap_owner
after insert on public.organizations
for each row execute function public.bootstrap_organization_owner();

-- Keep a minimal profile row for each authenticated account.
create or replace function public.bootstrap_profile()
returns trigger language plpgsql security definer
set search_path = public
as $
begin
  insert into public.profiles(id,display_name)
  values (new.id, coalesce(new.raw_user_meta_data->>'name', new.raw_user_meta_data->>'full_name'))
  on conflict (id) do nothing;
  return new;
end;
$;
create trigger auth_user_bootstrap_profile
after insert on auth.users
for each row execute function public.bootstrap_profile();

-- Security-definer membership check avoids recursive RLS policies.
create or replace function public.is_org_member(target_org uuid)
returns boolean language sql stable security definer
set search_path = public
as $$
  select exists (
    select 1 from public.organization_members m
    where m.organization_id = target_org and m.user_id = auth.uid()
  );
$$;

create or replace function public.has_org_role(target_org uuid, allowed public.member_role[])
returns boolean language sql stable security definer
set search_path = public
as $$
  select exists (
    select 1 from public.organization_members m
    where m.organization_id = target_org
      and m.user_id = auth.uid()
      and m.role = any(allowed)
  );
$$;

alter table public.profiles enable row level security;
alter table public.organizations enable row level security;
alter table public.organization_members enable row level security;
alter table public.sites enable row level security;
alter table public.agents enable row level security;
alter table public.devices enable row level security;
alter table public.telemetry enable row level security;
alter table public.alerts enable row level security;
alter table public.diagnostic_reports enable row level security;
alter table public.audit_log enable row level security;

create policy "profile self read" on public.profiles for select using (id = auth.uid());
create policy "profile self update" on public.profiles for update using (id = auth.uid()) with check (id = auth.uid());

create policy "org members read" on public.organizations for select using (public.is_org_member(id));
create policy "org authenticated create" on public.organizations for insert to authenticated with check (created_by = auth.uid());
create policy "org admins update" on public.organizations for update using (public.has_org_role(id, array['owner','admin']::public.member_role[])) with check (public.has_org_role(id, array['owner','admin']::public.member_role[]));

create policy "members list within org" on public.organization_members for select using (public.is_org_member(organization_id));
create policy "owners manage members" on public.organization_members for all using (public.has_org_role(organization_id, array['owner','admin']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin']::public.member_role[]));

create policy "sites read members" on public.sites for select using (public.is_org_member(organization_id));
create policy "admins manage sites" on public.sites for all using (public.has_org_role(organization_id, array['owner','admin']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin']::public.member_role[]));

create policy "agents read members" on public.agents for select using (public.is_org_member(organization_id));
create policy "admins manage agents" on public.agents for all using (public.has_org_role(organization_id, array['owner','admin']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin']::public.member_role[]));

create policy "devices read members" on public.devices for select using (public.is_org_member(organization_id));
create policy "operators manage inventory" on public.devices for all using (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[]));

create policy "telemetry read members" on public.telemetry for select using (public.is_org_member(organization_id));
create policy "operators manage telemetry" on public.telemetry for all using (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[]));

create policy "alerts read members" on public.alerts for select using (public.is_org_member(organization_id));
create policy "operators manage alerts" on public.alerts for all using (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[]));

create policy "diagnostics read members" on public.diagnostic_reports for select using (public.is_org_member(organization_id));
create policy "operators manage diagnostics" on public.diagnostic_reports for all using (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[])) with check (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[]));

create policy "audit read admins" on public.audit_log for select using (public.has_org_role(organization_id, array['owner','admin']::public.member_role[]));
create policy "operators append audit" on public.audit_log for insert with check (public.has_org_role(organization_id, array['owner','admin','operator']::public.member_role[]));

-- No anonymous access. Supabase service-role credentials must remain server-side.
revoke all on all tables in schema public from anon;
grant usage on schema public to authenticated;
grant select, insert, update on public.profiles to authenticated;
grant select, insert, update on public.organizations to authenticated;
grant select, insert, update, delete on public.organization_members to authenticated;
grant select, insert, update, delete on public.sites to authenticated;
grant select, insert, update, delete on public.agents to authenticated;
grant select, insert, update, delete on public.devices to authenticated;
grant select, insert, update, delete on public.telemetry to authenticated;
grant select, insert, update, delete on public.alerts to authenticated;
grant select, insert, update, delete on public.diagnostic_reports to authenticated;
grant select, insert on public.audit_log to authenticated;
