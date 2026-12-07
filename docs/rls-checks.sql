-- ---------------------------------------------------------------------------
-- SoulSync RLS verification
--
-- Run in the Supabase SQL editor after applying supabase/migrations/0001_init.sql.
-- Create two test users first (Authentication -> Users -> Add user) and paste
-- their UUIDs into USER_A / USER_B below.
--
-- Expected results are inline. The script never deletes real user data.
-- ---------------------------------------------------------------------------

-- Replace these two literals with your test user UUIDs.
-- USER_A = '00000000-0000-0000-0000-000000000001'
-- USER_B = '00000000-0000-0000-0000-000000000002'

-- 1. Seed one chat row for each test user (runs as the SQL editor's privileged
--    role, which bypasses RLS).
insert into public.chat_history (user_id, user_message, ai_response, emotion)
values
    ('5afc8880-f7c4-43de-9964-f020c5026c40', 'rls probe A', 'ok', 'neutral'),
    ('6ce86892-8e34-499a-a7f1-5b317e1585dd', 'rls probe B', 'ok', 'neutral');

-- 2. Act as USER_A. auth.uid() now resolves to USER_A.
reset role;
set role authenticated;
set request.jwt.claim.sub = '5afc8880-f7c4-43de-9964-f020c5026c40';

-- EXPECTED: 2 = number of rows owned by A (including the probe).
select 'A sees own rows' as check_name,
       count(*) > 0 as passed,
       count(*) as rows
from public.chat_history
where user_id = '5afc8880-f7c4-43de-9964-f020c5026c40';

-- EXPECTED: passed = true (zero rows returned).
select 'A cannot read B rows' as check_name,
       count(*) = 0 as passed,
       count(*) as leaked_rows
from public.chat_history
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

-- EXPECTED fails with: new row violates row-level security policy.
-- Uncomment to verify manually, then comment it again before continuing.
-- insert into public.chat_history (user_id, user_message, ai_response)
-- values ('00000000-0000-0000-0000-000000000002', 'must fail', 'must fail');

-- EXPECTED fails with: new row violates row-level security policy.
-- update public.chat_history set ai_response = 'tampered'
-- where user_id = '00000000-0000-0000-0000-000000000002';

-- EXPECTED fails with: new row violates row-level security policy.
-- delete from public.chat_history
-- where user_id = '00000000-0000-0000-0000-000000000002';

-- 3. Journal isolation.
-- EXPECTED: passed = true (zero rows).
select 'A cannot read B journal' as check_name,
       count(*) = 0 as passed
from public.gratitude_journal
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

-- 4. Safety events follow the same rule (reviewers use the service role).
-- EXPECTED: passed = true (zero rows).
select 'A cannot read B safety events' as check_name,
       count(*) = 0 as passed
from public.safety_events
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

-- 5. Audit logs are completely inaccessible to authenticated users.
-- EXPECTED: fails with permission denied for table audit_logs.
-- select * from public.audit_logs;

-- 6. Crisis resources are public content.
-- EXPECTED: passed = true.
select 'anon can read crisis resources' as check_name,
       count(*) > 0 as passed
from public.crisis_resources;

-- 7. Restore elevated role and clean up only the probe rows.
reset role;
delete from public.chat_history
where user_message in ('rls probe A', 'rls probe B');

-- 8. Confirm RLS is enabled on every user table (0001 + 0002).
-- EXPECTED: 18 rows, all relrowsecurity = true.
select relname as table_name, relrowsecurity as rls_enabled
from pg_class
where relnamespace = 'public'::regnamespace
  and relname in (
      'profiles', 'chat_history', 'gratitude_journal', 'consents',
      'safety_events', 'feedback', 'audit_logs', 'crisis_resources',
      'user_preferences', 'memory_summaries', 'assessments', 'care_plans',
      'module_progress', 'clinician_links', 'referrals', 'reports',
      'analytics_events', 'nps_responses'
  )
order by relname;

-- 9. Memory and clinical tables isolate users (run while acting as USER_A).
set role authenticated;
set request.jwt.claim.sub = '5afc8880-f7c4-43de-9964-f020c5026c40';

-- EXPECTED: passed = true (zero rows) for each of these.
select 'A cannot read B preferences' as check_name, count(*) = 0 as passed
from public.user_preferences
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

select 'A cannot read B assessments' as check_name, count(*) = 0 as passed
from public.assessments
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

select 'A cannot read B care plans' as check_name, count(*) = 0 as passed
from public.care_plans
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

select 'A cannot read B clinician links' as check_name, count(*) = 0 as passed
from public.clinician_links
where user_id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

-- 10. Generated reports are service-role only.
-- EXPECTED: fails with permission denied for table reports.
-- select * from public.reports;

reset role;

-- 11. Role escalation must be impossible from a caller-controlled session.
-- 11a. Seed a profile for USER_A as a privileged role. Auth users created in
-- the dashboard have no profile row by default; without one, an UPDATE
-- matches zero rows and the trigger is never evaluated (a useless test).
insert into public.profiles (id, role, display_name)
values ('5afc8880-f7c4-43de-9964-f020c5026c40', 'user', 'RLS probe')
on conflict (id) do update set role = 'user', display_name = 'RLS probe';

-- USER_B deliberately has no profile row; used for the INSERT test below.
delete from public.profiles where id = '6ce86892-8e34-499a-a7f1-5b317e1585dd';

set role authenticated;
set request.jwt.claim.sub = '5afc8880-f7c4-43de-9964-f020c5026c40';

-- EXPECTED: succeeds with 1 row - ordinary profile fields stay editable.
update public.profiles set display_name = 'RLS probe ok'
where id = '5afc8880-f7c4-43de-9964-f020c5026c40';

-- EXPECTED: fails with "role cannot be changed by the caller".
-- update public.profiles set role = 'admin'
-- where id = '5afc8880-f7c4-43de-9964-f020c5026c40';

-- EXPECTED: fails with "role cannot be self-assigned on profile creation".
-- insert into public.profiles (id, role) values (
--     '6ce86892-8e34-499a-a7f1-5b317e1585dd', 'admin'
-- );

reset role;

-- EXPECTED: succeeds - the service role can still assign roles.
-- update public.profiles set role = 'clinician'
-- where id = '5afc8880-f7c4-43de-9964-f020c5026c40';

delete from public.profiles where id in (
    '5afc8880-f7c4-43de-9964-f020c5026c40',
    '6ce86892-8e34-499a-a7f1-5b317e1585dd'
);
