# Velocity Sign Mapping Studio — Shared Trial

## 1. Update GitHub
Upload/replace `app.py`, `requirements.txt`, `README.md`, `supabase_setup.sql`, and the `assets` folder in the existing repository. Commit the changes.

## 2. Create the Supabase table
In Supabase → SQL Editor → New query, paste the contents of `supabase_setup.sql` and click Run.

## 3. Configure Streamlit Cloud Secrets
In Streamlit Cloud → app → Settings → Secrets, add:

```toml
APP_ACCESS_PASSWORD = "choose-a-strong-trial-password"
SUPABASE_URL = "https://YOUR_PROJECT_REF.supabase.co"
SUPABASE_SERVICE_ROLE_KEY = "YOUR_SERVICE_ROLE_KEY"
```

Get the project URL from Supabase Project Overview and the service-role key from Project Settings → API Keys. Store the key ONLY in Streamlit Cloud Secrets. Never commit it to GitHub or send it in chat. The service-role key bypasses RLS and must remain server-side.

## Trial limitations
- Synthetic/test data only.
- Shared password gate for both trial users; this is not individual user authentication.
- One shared workspace: latest generated mapping run replaces the previous run.
- Concurrent edits are last-write-wins.
- Collection status is shared.
- This is not production-ready; add individual accounts, audit history, backups and permissions before live use.
