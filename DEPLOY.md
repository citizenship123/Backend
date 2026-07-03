# Deploying Ilm AI (free, no credit card)

Stack: **Neon** (Postgres) + **Render** (backend API) + **Vercel** (frontend).
Total time ~15 minutes. Everything below is free tier.

> Note on the free tier: the Render backend **sleeps after ~15 min of inactivity**,
> so the first request after idle takes ~30–50s to wake. Uploaded *files* live on
> Render's ephemeral disk (lost on redeploy), but all chat/quiz data — chunks and
> embeddings — is stored in Neon and persists. For always-on + persistent file
> storage later, upgrade the Render plan and move uploads to S3/Supabase.

---

## 1. Database — Neon (2 min)

1. Go to https://neon.tech → sign up (GitHub login) → **Create project** (name it `ilm-ai`).
2. On the project dashboard, copy the **connection string**. It looks like:
   `postgresql://user:password@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require`
3. Keep it — this is your `DATABASE_URL`.

## 2. Backend — Render (5 min)

1. Go to https://render.com → sign up (GitHub login).
2. **New → Blueprint** → connect and pick the `ssamadjon3106/ilm-ai` repo.
   Render reads `render.yaml` and proposes the `ilm-ai-api` web service.
3. Click **Apply**. When prompted, set the two secret env vars:
   - `DATABASE_URL` = the Neon string from step 1
   - `GEMINI_API_KEY` = your Google Gemini API key
   (`JWT_SECRET_KEY` is generated automatically; the rest are preset.)
4. Wait for the first deploy to go green. Copy the service URL, e.g.
   `https://ilm-ai-api.onrender.com`.
5. Verify it's alive: open `https://ilm-ai-api.onrender.com/health` → should return ok.

## 3. Frontend — Vercel (5 min)

1. Go to https://vercel.com → sign up (GitHub login) → **Add New… → Project** →
   import `ssamadjon3106/ilm-ai`.
2. **Root Directory:** click *Edit* and set it to `frontend`.
3. **Environment Variables** — add:
   - `NEXT_PUBLIC_API_URL` = `https://ilm-ai-api.onrender.com/api/v1`
     (your Render URL from step 2, with `/api/v1` on the end)
4. Click **Deploy**. When it finishes you get a public URL like
   `https://ilm-ai.vercel.app` — that's your live app. Share it with anyone.

The backend already trusts any `*.vercel.app` origin, so CORS just works.
(For a custom domain, set `CORS_ORIGINS` on Render to that domain.)

## 4. Optional — Google sign-in

Email/password works out of the box. To enable "Sign in with Google":
- In Google Cloud Console → Credentials → your OAuth client → add your Vercel URL to
  **Authorized JavaScript origins**, and set `NEXT_PUBLIC_GOOGLE_CLIENT_ID` on Vercel.

---

## Updating later
Both Render and Vercel auto-redeploy on every `git push` to `main`. Just push.
