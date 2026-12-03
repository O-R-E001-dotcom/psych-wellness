-- ---------------------------------------------------------------------------
-- SoulSync AI - initial schema
-- Run with: supabase db push   (or paste into the Supabase SQL editor)
-- ---------------------------------------------------------------------------

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- Profiles
-- ---------------------------------------------------------------------------
create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    display_name text,
    locale text not null default 'en-NG',
    age_band text check (
        age_band in ('under_18', '18_24', '25_34', '35_44', '45_plus', 'unknown')
    ),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Chat history
-- ---------------------------------------------------------------------------
create table if not exists public.chat_history (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    user_message text not null,
    ai_response text not null,
    emotion text,
    confidence numeric(5, 4) check (confidence is null or (confidence >= 0 and confidence <= 1)),
    model text,
    created_at timestamptz not null default now()
);

create index if not exists chat_history_user_created_idx
    on public.chat_history (user_id, created_at desc);

-- ---------------------------------------------------------------------------
-- Gratitude journal / mood
-- ---------------------------------------------------------------------------
create table if not exists public.gratitude_journal (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    entry text not null,
    mood_score integer not null check (mood_score between 1 and 10),
    entry_date date not null default current_date,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, entry_date)
);

create index if not exists gratitude_journal_user_date_idx
    on public.gratitude_journal (user_id, entry_date desc);

-- ---------------------------------------------------------------------------
-- Consent records (audit trail; append-only)
-- ---------------------------------------------------------------------------
create table if not exists public.consents (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    version text not null,
    method text not null default 'web',
    consented_at timestamptz not null default now(),
    metadata jsonb not null default '{}'::jsonb
);

create index if not exists consents_user_idx on public.consents (user_id, consented_at desc);

-- ---------------------------------------------------------------------------
-- Safety events (crisis flags, human review queue)
-- ---------------------------------------------------------------------------
create table if not exists public.safety_events (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    severity text not null check (severity in ('low', 'moderate', 'high', 'imminent')),
    detected_by text not null,
    action_taken text,
    message_excerpt text,
    reviewed_at timestamptz,
    reviewer_id uuid references auth.users(id) on delete set null,
    created_at timestamptz not null default now()
);

create index if not exists safety_events_review_idx
    on public.safety_events (reviewed_at, created_at desc);

-- ---------------------------------------------------------------------------
-- Response feedback
-- ---------------------------------------------------------------------------
create table if not exists public.feedback (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    chat_id uuid references public.chat_history(id) on delete set null,
    rating smallint not null check (rating in (-1, 1)),
    reason text,
    created_at timestamptz not null default now()
);

create index if not exists feedback_user_idx on public.feedback (user_id, created_at desc);

-- ---------------------------------------------------------------------------
-- Audit log (service-role only)
-- ---------------------------------------------------------------------------
create table if not exists public.audit_logs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references auth.users(id) on delete set null,
    action text not null,
    resource text,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Content-managed crisis resources
-- ---------------------------------------------------------------------------
create table if not exists public.crisis_resources (
    id uuid primary key default gen_random_uuid(),
    country_code text not null default 'NG',
    name text not null,
    number text not null,
    url text,
    active boolean not null default true,
    sort_order integer not null default 0,
    created_at timestamptz not null default now(),
    unique (country_code, name)
);

-- ---------------------------------------------------------------------------
-- updated_at trigger
-- ---------------------------------------------------------------------------
create or replace function public.handle_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at
before update on public.profiles
for each row execute function public.handle_updated_at();

drop trigger if exists gratitude_journal_set_updated_at on public.gratitude_journal;
create trigger gratitude_journal_set_updated_at
before update on public.gratitude_journal
for each row execute function public.handle_updated_at();

-- ---------------------------------------------------------------------------
-- Row-Level Security
-- ---------------------------------------------------------------------------
alter table public.profiles enable row level security;
alter table public.chat_history enable row level security;
alter table public.gratitude_journal enable row level security;
alter table public.consents enable row level security;
alter table public.safety_events enable row level security;
alter table public.feedback enable row level security;
alter table public.audit_logs enable row level security;
alter table public.crisis_resources enable row level security;

-- Profiles: users can read/update only their own profile.
create policy "profiles_select_own"
    on public.profiles for select
    to authenticated
    using (id = auth.uid());

create policy "profiles_insert_own"
    on public.profiles for insert
    to authenticated
    with check (id = auth.uid());

create policy "profiles_update_own"
    on public.profiles for update
    to authenticated
    using (id = auth.uid())
    with check (id = auth.uid());

-- Chat history: full CRUD scoped to the owner.
create policy "chat_history_select_own"
    on public.chat_history for select
    to authenticated
    using (user_id = auth.uid());

create policy "chat_history_insert_own"
    on public.chat_history for insert
    to authenticated
    with check (user_id = auth.uid());

create policy "chat_history_update_own"
    on public.chat_history for update
    to authenticated
    using (user_id = auth.uid())
    with check (user_id = auth.uid());

create policy "chat_history_delete_own"
    on public.chat_history for delete
    to authenticated
    using (user_id = auth.uid());

-- Journal: full CRUD scoped to the owner.
create policy "gratitude_journal_select_own"
    on public.gratitude_journal for select
    to authenticated
    using (user_id = auth.uid());

create policy "gratitude_journal_insert_own"
    on public.gratitude_journal for insert
    to authenticated
    with check (user_id = auth.uid());

create policy "gratitude_journal_update_own"
    on public.gratitude_journal for update
    to authenticated
    using (user_id = auth.uid())
    with check (user_id = auth.uid());

create policy "gratitude_journal_delete_own"
    on public.gratitude_journal for delete
    to authenticated
    using (user_id = auth.uid());

-- Consents: append-only for users.
create policy "consents_select_own"
    on public.consents for select
    to authenticated
    using (user_id = auth.uid());

create policy "consents_insert_own"
    on public.consents for insert
    to authenticated
    with check (user_id = auth.uid());

-- Safety events: users can see and create their own; reviewers use service role.
create policy "safety_events_select_own"
    on public.safety_events for select
    to authenticated
    using (user_id = auth.uid());

create policy "safety_events_insert_own"
    on public.safety_events for insert
    to authenticated
    with check (user_id = auth.uid());

-- Feedback: users can see and create their own.
create policy "feedback_select_own"
    on public.feedback for select
    to authenticated
    using (user_id = auth.uid());

create policy "feedback_insert_own"
    on public.feedback for insert
    to authenticated
    with check (user_id = auth.uid());

-- Audit logs: intentionally no user policies. Only service role can access.
-- Crisis resources: public read-only content.
create policy "crisis_resources_public_read"
    on public.crisis_resources for select
    to anon, authenticated
    using (active = true);

-- ---------------------------------------------------------------------------
-- Grants
-- ---------------------------------------------------------------------------
grant usage on schema public to anon, authenticated;

grant select on public.crisis_resources to anon, authenticated;

grant select, insert, update, delete on public.chat_history to authenticated;
grant select, insert, update, delete on public.gratitude_journal to authenticated;
grant select, insert on public.consents to authenticated;
grant select, insert on public.safety_events to authenticated;
grant select, insert on public.feedback to authenticated;
grant select, insert, update on public.profiles to authenticated;

revoke all on public.audit_logs from anon, authenticated;
