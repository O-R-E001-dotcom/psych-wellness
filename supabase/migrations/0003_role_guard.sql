-- ---------------------------------------------------------------------------
-- SoulSync AI - role assignment guard
--
-- 0002 added public.profiles.role, but 0001's profiles_insert_own / update_own
-- policies only check `id = auth.uid()`. An authenticated user could therefore
-- INSERT or UPDATE their own profile with role='admin' and pass every
-- require_role() check in the API (admin console, clinician reports, etc.).
--
-- This trigger makes role changes impossible for caller-controlled sessions.
-- The service role (backend) and privileged SQL roles remain able to assign
-- roles, so the admin bootstrap and future role-management tooling still work.
-- ---------------------------------------------------------------------------

create or replace function public.enforce_profile_role_assignment()
returns trigger
language plpgsql
as $$
begin
    -- PostgREST runs user requests as `authenticated` (or `anon`). Everything
    -- else (service_role, postgres, auth maintenance roles) is trusted.
    if current_user in ('authenticated', 'anon') then
        if tg_op = 'INSERT' then
            if coalesce(new.role, 'user') <> 'user' then
                raise exception 'role cannot be self-assigned on profile creation';
            end if;
        elsif new.role is distinct from old.role then
            raise exception 'role cannot be changed by the caller';
        end if;
    end if;
    return new;
end;
$$;

drop trigger if exists profiles_role_guard on public.profiles;
create trigger profiles_role_guard
before insert or update on public.profiles
for each row execute function public.enforce_profile_role_assignment();

grant execute on function public.enforce_profile_role_assignment() to authenticated, anon;

-- Defense in depth: remove the blanket column-level UPDATE grant so a future
-- client cannot send `role` in a profile patch. The explicit column grant below
-- keeps display_name/locale/age_band editable by their owner.
revoke update on public.profiles from authenticated;
grant update (display_name, locale, age_band) on public.profiles to authenticated;
