-- ---------------------------------------------------------------------------
-- Restore table-level UPDATE on public.profiles for authenticated users.
--
-- 0003 revoked blanket UPDATE and granted only column-level privileges
-- (display_name, locale, age_band). In practice that left authenticated
-- sessions unable to update their own profile at all, producing
-- "permission denied for table profiles" (SQLSTATE 42501).
--
-- The security guard does not depend on the column grant: the
-- profiles_role_guard trigger from 0003 still rejects any role change made by
-- an authenticated/anon session. Restoring table-level UPDATE keeps ordinary
-- profile edits working while role assignment stays service-role only.
-- ---------------------------------------------------------------------------

grant update on public.profiles to authenticated;
