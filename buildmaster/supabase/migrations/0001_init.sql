-- BuildMaster AI — initial schema
-- Hierarchy: Company → Project → Tower → Floor → Zone → Discipline → Activity → BOQ Item
-- Multi-tenant: every row carries company_id; RLS grants access to members of that company.

create extension if not exists "pgcrypto";

-- ───────────────────────── Companies & membership ─────────────────────────
create table public.companies (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  code text,
  address text,
  phone text,
  currency text not null default 'USD',
  created_by uuid not null default auth.uid() references auth.users(id),
  created_at timestamptz not null default now()
);

create table public.company_members (
  company_id uuid not null references public.companies(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null default 'engineer' check (role in ('owner','admin','engineer','viewer')),
  created_at timestamptz not null default now(),
  primary key (company_id, user_id)
);

create or replace function public.is_member(cid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.company_members m where m.company_id = cid and m.user_id = auth.uid());
$$;

create or replace function public.can_write(cid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.company_members m
                 where m.company_id = cid and m.user_id = auth.uid() and m.role <> 'viewer');
$$;

-- creator becomes owner automatically
create or replace function public.add_company_owner() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.company_members(company_id, user_id, role) values (new.id, new.created_by, 'owner')
  on conflict do nothing;
  return new;
end $$;
create trigger trg_company_owner after insert on public.companies
for each row execute function public.add_company_owner();

-- ───────────────────────── Master data ─────────────────────────
create table public.contractors (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  name text not null,
  specialty text,
  phone text,
  email text,
  notes text,
  created_at timestamptz not null default now()
);

create table public.disciplines (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  name text not null,
  code text,
  created_at timestamptz not null default now()
);

create table public.projects (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  name text not null,
  code text,
  location text,
  client text,
  status text not null default 'planning' check (status in ('planning','active','on_hold','completed')),
  budget numeric(18,2) not null default 0,
  start_date date,
  end_date date,
  description text,
  created_at timestamptz not null default now()
);

-- company_id of every project child is derived from the project (cannot be spoofed)
create or replace function public.set_company_from_project() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  select p.company_id into new.company_id from public.projects p where p.id = new.project_id;
  if new.company_id is null then raise exception 'project % not found', new.project_id; end if;
  return new;
end $$;

create table public.towers (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  name text not null,
  code text,
  basements int not null default 0,
  typical_floors int not null default 0,
  floor_height numeric(6,2) not null default 3.2,
  status text not null default 'planning',
  created_at timestamptz not null default now()
);

create table public.floors (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  tower_id uuid not null references public.towers(id) on delete cascade,
  name text not null,
  level_type text not null check (level_type in ('basement','ground','typical','roof')),
  level_no int not null default 0,
  elevation numeric(8,2) not null default 0,
  created_at timestamptz not null default now()
);

create table public.zones (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  tower_id uuid references public.towers(id) on delete cascade,
  floor_id uuid references public.floors(id) on delete cascade,
  name text not null,
  created_at timestamptz not null default now()
);

create table public.activities (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  tower_id uuid references public.towers(id) on delete set null,
  floor_id uuid references public.floors(id) on delete set null,
  zone_id uuid references public.zones(id) on delete set null,
  discipline_id uuid references public.disciplines(id) on delete set null,
  contractor_id uuid references public.contractors(id) on delete set null,
  predecessor_id uuid references public.activities(id) on delete set null,
  code text,
  name text not null,
  planned_start date,
  planned_end date,
  actual_start date,
  actual_end date,
  weight numeric(8,2) not null default 1,
  progress numeric(5,2) not null default 0 check (progress between 0 and 100),
  status text not null default 'not_started' check (status in ('not_started','in_progress','completed','on_hold')),
  created_at timestamptz not null default now()
);

create table public.contracts (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  tower_id uuid references public.towers(id) on delete set null,
  contractor_id uuid references public.contractors(id) on delete set null,
  contract_no text not null,
  scope text,
  contract_date date,
  start_date date,
  end_date date,
  original_value numeric(18,2) not null default 0,
  retention_pct numeric(5,2) not null default 5,
  advance_pct numeric(5,2) not null default 0,
  status text not null default 'active' check (status in ('draft','active','completed','terminated')),
  notes text,
  created_at timestamptz not null default now()
);

create table public.contract_variations (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  contract_id uuid not null references public.contracts(id) on delete cascade,
  ref text,
  description text,
  amount numeric(18,2) not null default 0,
  date date,
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at timestamptz not null default now()
);

create table public.payments (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  contract_id uuid not null references public.contracts(id) on delete cascade,
  ref text,
  type text not null default 'progress' check (type in ('advance','progress','final')),
  date date,
  gross_amount numeric(18,2) not null default 0,
  retention_amount numeric(18,2) not null default 0,
  advance_recovery numeric(18,2) not null default 0,
  net_amount numeric(18,2) not null default 0,
  status text not null default 'paid' check (status in ('certified','paid')),
  created_at timestamptz not null default now()
);

create table public.boq_items (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  tower_id uuid references public.towers(id) on delete set null,
  floor_id uuid references public.floors(id) on delete set null,
  zone_id uuid references public.zones(id) on delete set null,
  discipline_id uuid references public.disciplines(id) on delete set null,
  activity_id uuid references public.activities(id) on delete set null,
  contract_id uuid references public.contracts(id) on delete set null,
  contractor_id uuid references public.contractors(id) on delete set null,
  item_code text not null,
  description text not null,
  unit text not null check (unit in ('m','m2','m3','kg','ton','pcs','ls')),
  contract_qty numeric(18,3) not null default 0,
  approved_qty numeric(18,3) not null default 0,
  executed_qty numeric(18,3) not null default 0,
  unit_rate numeric(18,2) not null default 0,
  start_date date,
  completion_date date,
  status text not null default 'not_started' check (status in ('not_started','in_progress','completed','on_hold')),
  created_at timestamptz not null default now(),
  -- derived values (single source of truth: the same formulas as src/lib/calc.ts)
  remaining_qty numeric(18,3) generated always as (approved_qty - executed_qty) stored,
  contract_value numeric(18,2) generated always as (contract_qty * unit_rate) stored,
  executed_value numeric(18,2) generated always as (executed_qty * unit_rate) stored,
  remaining_value numeric(18,2) generated always as ((approved_qty - executed_qty) * unit_rate) stored
);

create table public.progress_entries (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  boq_item_id uuid not null references public.boq_items(id) on delete cascade,
  date date not null default current_date,
  quantity numeric(18,3) not null,
  note text,
  created_at timestamptz not null default now()
);

create table public.materials (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  name text not null,
  code text,
  unit text not null default 'ton',
  unit_cost numeric(18,2) not null default 0,
  min_stock numeric(18,3) not null default 0,
  created_at timestamptz not null default now()
);

create table public.material_transactions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  material_id uuid not null references public.materials(id) on delete cascade,
  tower_id uuid references public.towers(id) on delete set null,
  type text not null check (type in ('in','out')),
  quantity numeric(18,3) not null,
  date date not null default current_date,
  ref text,
  note text,
  created_at timestamptz not null default now()
);

create table public.documents (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references public.companies(id) on delete cascade,
  project_id uuid not null references public.projects(id) on delete cascade,
  tower_id uuid references public.towers(id) on delete set null,
  contract_id uuid references public.contracts(id) on delete set null,
  category text not null default 'drawing' check (category in ('drawing','specification','contract','report','other')),
  title text not null,
  file_path text not null,
  file_name text,
  size bigint,
  mime text,
  created_at timestamptz not null default now()
);

-- Executed quantity is maintained from progress entries
create or replace function public.apply_progress_entry() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if tg_op in ('INSERT','UPDATE') then
    update public.boq_items set executed_qty = executed_qty + new.quantity where id = new.boq_item_id;
  end if;
  if tg_op in ('DELETE','UPDATE') then
    update public.boq_items set executed_qty = executed_qty - old.quantity where id = old.boq_item_id;
  end if;
  return null;
end $$;
create trigger trg_progress_apply after insert or update or delete on public.progress_entries
for each row execute function public.apply_progress_entry();

-- ───────────────────────── Triggers & RLS (generic) ─────────────────────────
do $$
declare t text;
begin
  foreach t in array array['towers','floors','zones','activities','contracts','contract_variations','payments',
                           'boq_items','progress_entries','materials','material_transactions','documents'] loop
    execute format('create trigger trg_%1$s_company before insert or update of project_id on public.%1$I
                    for each row execute function public.set_company_from_project()', t);
    execute format('create index on public.%I (project_id)', t);
  end loop;

  foreach t in array array['contractors','disciplines','projects','towers','floors','zones','activities','contracts',
                           'contract_variations','payments','boq_items','progress_entries','materials',
                           'material_transactions','documents'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('create policy "%1$s_select" on public.%1$I for select using (public.is_member(company_id))', t);
    execute format('create policy "%1$s_insert" on public.%1$I for insert with check (public.can_write(company_id))', t);
    execute format('create policy "%1$s_update" on public.%1$I for update using (public.can_write(company_id))
                      with check (public.can_write(company_id))', t);
    execute format('create policy "%1$s_delete" on public.%1$I for delete using (public.can_write(company_id))', t);
    execute format('create index on public.%I (company_id)', t);
  end loop;
end $$;

-- Note: WITH CHECK is evaluated after BEFORE triggers, so project children are checked against the
-- company_id derived from their project.

alter table public.companies enable row level security;
create policy companies_select on public.companies for select using (public.is_member(id) or created_by = auth.uid());
create policy companies_insert on public.companies for insert with check (created_by = auth.uid());
create policy companies_update on public.companies for update using (public.can_write(id));
create policy companies_delete on public.companies for delete using (
  exists (select 1 from public.company_members m where m.company_id = id and m.user_id = auth.uid() and m.role = 'owner'));

alter table public.company_members enable row level security;
create policy members_select on public.company_members for select using (public.is_member(company_id));
create policy members_manage on public.company_members for all using (
  exists (select 1 from public.company_members m where m.company_id = company_members.company_id
          and m.user_id = auth.uid() and m.role in ('owner','admin')));

-- ───────────────────────── Storage ─────────────────────────
-- Files are stored at  documents/<company_id>/<project_id>/<uuid>-<filename>
insert into storage.buckets (id, name, public) values ('documents', 'documents', false)
on conflict (id) do nothing;

create policy "docs_read" on storage.objects for select
  using (bucket_id = 'documents' and public.is_member(((storage.foldername(name))[1])::uuid));
create policy "docs_write" on storage.objects for insert
  with check (bucket_id = 'documents' and public.can_write(((storage.foldername(name))[1])::uuid));
create policy "docs_delete" on storage.objects for delete
  using (bucket_id = 'documents' and public.can_write(((storage.foldername(name))[1])::uuid));
