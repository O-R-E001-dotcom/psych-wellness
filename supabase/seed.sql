-- Seed crisis resources. Verify numbers with the provider before launch.
insert into public.crisis_resources (country_code, name, number, url, sort_order)
values
    ('NG', 'MANI (Mentally Aware Nigeria Initiative)', '08091116264', 'https://mentallyaware.org', 10),
    ('NG', 'Nigeria Suicide Prevention Initiative', '08062106257', null, 20),
    ('NG', 'Lagos State Help Line', '767', null, 30),
    ('NG', 'Nigeria Emergency Number', '112', null, 40)
on conflict (country_code, name) do update
set number = excluded.number,
    url = excluded.url,
    sort_order = excluded.sort_order,
    active = true;
