# Deploying Ilm AI

The production stack uses Neon PostgreSQL, private Neon Object Storage
for document originals, a Render API, and a Vercel frontend. Render and Vercel track the
`production` branch. External service charges may apply.

## 1. Database and storage

Keep the production Neon PostgreSQL connection string as `DATABASE_URL`.
Create a private Object Storage bucket on the same production Neon branch.
Use its S3-compatible branch endpoint and a scoped storage credential with
object read, write, and delete access. Do not commit the credentials. Neon's
[Free plan includes 5 GB of Object Storage](https://neon.com/blog/neon-free-plan-1-gb-per-project);
check project usage before relying on the free allowance.

The API checks bucket access at startup. Configure these Render variables
before releasing the storage-enabled backend:

```text
STORAGE_TYPE=s3
S3_ENDPOINT_URL=<Neon S3-compatible branch endpoint>
AWS_S3_BUCKET_NAME=<private bucket>
AWS_REGION=<Neon storage region>
AWS_ACCESS_KEY_ID=<scoped storage access key>
AWS_SECRET_ACCESS_KEY=<scoped storage secret key>
```

Existing database records that point to local files are not moved
automatically. Copy available originals from the old instance or a backup
before replacing that instance. An original already lost from ephemeral
storage cannot be reconstructed from extracted chunks.

## 2. Backend on Render

Apply `render.yaml` to the `ssamadjon3106/ilm-ai` repository. Set
`DATABASE_URL`, `GEMINI_API_KEY`, and the storage variables above; Render
generates `SECRET_KEY` and `JWT_SECRET_KEY`. Set `FRONTEND_URL` to the exact
Vercel origin and add any additional allowed origins to `CORS_ORIGINS`.

Password reset needs one HTTPS sender. For Brevo, set `EMAIL_PROVIDER=brevo`,
`BREVO_API_KEY`, and a verified `EMAIL_FROM`. Its [free plan includes 300 daily
email sends](https://help.brevo.com/hc/en-us/articles/208589409-About-Brevo-s-pricing-plans).
Brevo requires a real organization postal address in outgoing mail. To keep
your own visible From address, authenticate a domain you control; Brevo
[rewrites free Gmail/Yahoo senders](https://help.brevo.com/hc/en-us/articles/14925263522578-Comply-with-Gmail-Yahoo-and-Microsoft-s-requirements-for-email-senders).

For a personal Gmail sender, set `EMAIL_PROVIDER=gmail`, `EMAIL_FROM` to the
same mailbox, `GMAIL_SENDER_EMAIL`, `GMAIL_OAUTH_CLIENT_ID`,
`GMAIL_OAUTH_CLIENT_SECRET`, and `GMAIL_OAUTH_REFRESH_TOKEN` on Render. The
mailbox owner must grant the OAuth client only the `gmail.send` scope. Use a
separate OAuth client from public Google sign-in. A Gmail OAuth app left in
Testing mode may issue refresh tokens that expire after seven days; verify its
consent-screen publication status before relying on it in production.

Both providers use HTTPS because Render's Free web service [blocks outbound
SMTP ports](https://render.com/docs/free). Until the chosen provider is fully
configured, the reset request endpoint returns 503. Verify readiness at
`/health/ready`; it checks the database. A green health response does not prove
email or AI delivery.

## 3. Frontend on Vercel

Import the repository with `frontend` as its root directory. Set
`NEXT_PUBLIC_API_URL` to the Render URL plus `/api/v1`. If using a different
Google OAuth web client, set `NEXT_PUBLIC_GOOGLE_CLIENT_ID` and authorize the
Vercel origin in that client's configuration.

## 4. Release

Push and validate `development`, then open a pull request from `development`
to `production`. Check backend tests and migrations, lint, frontend build,
mobile bundle, and the preview before merging. After the production deploy,
verify `/health/ready`, sign-in, password reset delivery if configured, and
an authenticated document upload and download. Keep a rollback commit and
avoid downgrading a live database schema without a separate migration plan.
