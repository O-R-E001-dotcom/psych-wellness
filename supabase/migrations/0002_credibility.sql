-- ---------------------------------------------------------------------------
-- SoulSync AI - credibility features
-- Conversation memory, clinical screening, clinician workflow, analytics and
-- admin/safety console. Apply after 0001_init.sql.
-- ---------------------------------------------------------------------------

-- ---------------------------------------------------------------------------
-- Roles and richer chat metadata
-- ---------------------------------------------------------------------------
alter table public.profiles
    add column if not exists role text not null default 'user';

do $$
begin
    if not exists (
        select 1 from pg_constraint where conname = 'profiles_role_check'
    ) then
        alter table public.profiles
            add constraint profiles_role_check
            check (role in ('user', 'clinician', 'admin'));
    end if;
end $$;

alter table public.chat_history add column if not exists locale text;
alter table public.chat_history add column if not exists latency_ms integer;
alter table public.chat_history add column if not exists tokens_in integer;
alter table public.chat_history add column if not exists tokens_out integer;

alter table public.crisis_resources
    add column if not exists locale text not null default 'en-NG';

create index if not exists chat_history_emotion_idx
    on public.chat_history (emotion, created_at desc);

-- ---------------------------------------------------------------------------
-- Conversation memory
-- ---------------------------------------------------------------------------
create table if not exists public.user_preferences (
    user_id uuid primary key references auth.users(id) on delete cascade,
    locale text not null default 'en-NG',
    response_style text check (
        response_style is null
        or response_style in ('concise', 'balanced', 'reflective')
    ),
    tone text check (
        tone is null or tone in ('warm', 'direct', 'playful', 'calm')
    ),
    topics text[] not null default '{}'::text[],
    display_name text,
    updated_at timestamptz not null default now()
);

create table if not exists public.memory_summaries (
    user_id uuid primary key references auth.users(id) on delete cascade,
    summary text not null,
    turns_covered integer not null default 0,
    updated_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Clinical: screening, care plans, module progress
-- ---------------------------------------------------------------------------
create table if not exists public.assessments (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    instrument text not null check (instrument in ('phq-9', 'gad-7')),
    answers jsonb not null,
    score integer not null check (score >= 0),
    severity text not null,
    flagged boolean not null default false,
    created_at timestamptz not null default now()
);

create index if not exists assessments_user_created_idx
    on public.assessments (user_id, created_at desc);

create table if not exists public.care_plans (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    plan jsonb not null,
    active boolean not null default true,
    created_at timestamptz not null default now()
);

create index if not exists care_plans_user_active_idx
    on public.care_plans (user_id, active, created_at desc);

create table if not exists public.module_progress (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    module_id text not null,
    status text not null default 'in_progress'
        check (status in ('not_started', 'in_progress', 'completed')),
    steps_completed jsonb not null default '[]'::jsonb,
    updated_at timestamptz not null default now(),
    unique (user_id, module_id)
);

-- ---------------------------------------------------------------------------
-- Clinician workflow
-- ---------------------------------------------------------------------------
create table if not exists public.clinician_links (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    code text not null unique,
    clinician_email text not null,
    scopes jsonb not null default '["summary"]'::jsonb,
    status text not null default 'active'
        check (status in ('active', 'revoked', 'expired')),
    expires_at timestamptz not null,
    created_at timestamptz not null default now()
);

create index if not exists clinician_links_user_idx
    on public.clinician_links (user_id, created_at desc);

create table if not exists public.referrals (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    clinician_email text not null,
    reason text not null,
    urgency text not null default 'routine'
        check (urgency in ('routine', 'soon', 'urgent')),
    status text not null default 'requested'
        check (status in ('requested', 'contacted', 'scheduled', 'closed')),
    created_at timestamptz not null default now()
);

create index if not exists referrals_user_idx
    on public.referrals (user_id, created_at desc);

-- Generated reports are an access trail; only the service role may write them.
create table if not exists public.reports (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    share_id uuid references public.clinician_links(id) on delete set null,
    payload jsonb not null,
    created_at timestamptz not null default now()
);

create index if not exists reports_user_idx on public.reports (user_id, created_at desc);

-- ---------------------------------------------------------------------------
-- Analytics
-- ---------------------------------------------------------------------------
create table if not exists public.analytics_events (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references auth.users(id) on delete set null,
    name text not null,
    properties jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

create index if not exists analytics_events_name_created_idx
    on public.analytics_events (name, created_at desc);

create table if not exists public.nps_responses (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    score integer not null check (score between 0 and 10),
    comment text,
    created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Row-Level Security
-- ---------------------------------------------------------------------------
alter table public.user_preferences enable row level security;
alter table public.memory_summaries enable row level security;
alter table public.assessments enable row level security;
alter table public.care_plans enable row level security;
alter table public.module_progress enable row level security;
alter table public.clinician_links enable row level security;
alter table public.referrals enable row level security;
alter table public.reports enable row level security;
alter table public.analytics_events enable row level security;
alter table public.nps_responses enable row level security;

-- Preferences: owner CRUD
create policy "user_preferences_select_own" on public.user_preferences
    for select to authenticated using (user_id = auth.uid());
create policy "user_preferences_insert_own" on public.user_preferences
    for insert to authenticated with check (user_id = auth.uid());
create policy "user_preferences_update_own" on public.user_preferences
    for update to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid());

-- Memory summaries: owner CRUD (backend writes with the user's JWT)
create policy "memory_summaries_select_own" on public.memory_summaries
    for select to authenticated using (user_id = auth.uid());
create policy "memory_summaries_insert_own" on public.memory_summaries
    for insert to authenticated with check (user_id = auth.uid());
create policy "memory_summaries_update_own" on public.memory_summaries
    for update to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid());

-- Assessments: owner read + insert
create policy "assessments_select_own" on public.assessments
    for select to authenticated using (user_id = auth.uid());
create policy "assessments_insert_own" on public.assessments
    for insert to authenticated with check (user_id = auth.uid());

-- Care plans: owner CRUD
create policy "care_plans_select_own" on public.care_plans
    for select to authenticated using (user_id = auth.uid());
create policy "care_plans_insert_own" on public.care_plans
    for insert to authenticated with check (user_id = auth.uid());
create policy "care_plans_update_own" on public.care_plans
    for update to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid());

-- Module progress: owner CRUD
create policy "module_progress_select_own" on public.module_progress
    for select to authenticated using (user_id = auth.uid());
create policy "module_progress_insert_own" on public.module_progress
    for insert to authenticated with check (user_id = auth.uid());
create policy "module_progress_update_own" on public.module_progress
    for update to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid());

-- Clinician shares: owner can create, list and revoke. Clinicians read via the
-- service role from the audited report endpoint only.
create policy "clinician_links_select_own" on public.clinician_links
    for select to authenticated using (user_id = auth.uid());
create policy "clinician_links_insert_own" on public.clinician_links
    for insert to authenticated with check (user_id = auth.uid());
create policy "clinician_links_update_own" on public.clinician_links
    for update to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid());

-- Referrals: owner read + insert
create policy "referrals_select_own" on public.referrals
    for select to authenticated using (user_id = auth.uid());
create policy "referrals_insert_own" on public.referrals
    for insert to authenticated with check (user_id = auth.uid());

-- Analytics events: insert-only for users; admins read via service role.
create policy "analytics_events_insert_own" on public.analytics_events
    for insert to authenticated with check (user_id = auth.uid());

-- NPS: owner insert only.
create policy "nps_responses_insert_own" on public.nps_responses
    for insert to authenticated with check (user_id = auth.uid());

-- Reports: intentionally no user policies. Service role only.

-- ---------------------------------------------------------------------------
-- Grants
-- ---------------------------------------------------------------------------
grant select, insert, update on public.user_preferences to authenticated;
grant select, insert, update on public.memory_summaries to authenticated;
grant select, insert on public.assessments to authenticated;
grant select, insert, update on public.care_plans to authenticated;
grant select, insert, update on public.module_progress to authenticated;
grant select, insert, update on public.clinician_links to authenticated;
grant select, insert on public.referrals to authenticated;
grant insert on public.analytics_events to authenticated;
grant insert on public.nps_responses to authenticated;

revoke all on public.reports from anon, authenticated;
revoke all on public.analytics_events from anon;
revoke all on public.nps_responses from anon;
