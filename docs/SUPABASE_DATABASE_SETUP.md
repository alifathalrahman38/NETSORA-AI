# NETSORA AI — Supabase database setup

The database schema is committed under `supabase/migrations/`. It is designed for PostgreSQL on Supabase and supports multiple organizations and sites with tenant isolation.

## What is included

- Authentication-linked user profiles and organization membership.
- Roles: owner, admin, operator, viewer.
- Multiple sites and local Agents per organization.
- Vendor-neutral device inventory with identity evidence and confidence.
- Time-series telemetry, alerts, AI diagnostic reports, and audit records.
- Row Level Security (RLS) on every application table.
- New organization creators are automatically assigned the owner role.
- No router passwords, SNMP secrets, private keys, or service-role keys are stored in this schema.

## Free hosting choice

Use a Supabase Free project for the first test environment. Free-plan quotas, inactivity pausing, backups, and storage limits can change; review the current plan limits before using it for production or school-critical monitoring. Do not treat a free project as a high-availability production service.

## Provisioning

1. Connect the Supabase service to ChatGPT using the Supabase connection prompt.
2. Create a project named `netsora-ai` in a region close to the intended users (choose the nearest available region; database region is difficult to change later).
3. Open the project's SQL Editor and apply the complete migration:
   `supabase/migrations/202612220001_initial_netsora_schema.sql`
4. Enable email authentication. Keep public sign-up disabled if this is a private school deployment; invite only authorized operators.
5. Copy the Project URL and anon/publishable key into the app's runtime configuration. These are public-client values and must still be protected by RLS.
6. Never put the service-role key or database password in Android assets, JavaScript, GitHub, or an Agent config distributed to users.
7. Keep Agent enrollment and telemetry writes behind a server-side function or a separately authenticated Agent endpoint. Do not grant an Agent the service-role key.

## Environment variables

For a trusted server-side component only:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY` (public client key; safe to expose only with RLS and correct policies)
- `SUPABASE_SERVICE_ROLE_KEY` (server only; never ship to a browser or APK)

The app should not connect directly to PostgreSQL with a database password. Use Supabase Auth and the HTTPS Data API with RLS, or a trusted backend.

## Important operational boundary

This commit creates the database schema and deployment instructions in GitHub. It does not create a hosted Supabase project or apply the migration: that requires connecting an authorized Supabase account and selecting the project/region. No paid service is enabled by this change.
