# Cloud Run deployment (backend)

This deploys the **FastAPI + WebSocket** backend to **Google Cloud Run** and (optionally) stores proof-of-work captures in **Google Cloud Storage**.

## Prereqs

- Install Google Cloud SDK (`gcloud`)
- Have a Google Cloud project and billing enabled
- Enable APIs:
  - Cloud Run
  - Cloud Build
  - Artifact Registry (or Container Registry)
  - Cloud Storage (optional, for captures)

## 1) Authenticate & select project

```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud config set run/region YOUR_REGION
```

## 2) (Optional) Create a Cloud Storage bucket for captures

```bash
export BUCKET=liveassist-captures-YOUR_UNIQUE_SUFFIX
gcloud storage buckets create gs://$BUCKET --location=YOUR_REGION
```

If you want `make_public()` to succeed, grant public read on objects (you can also skip this and keep them private).

## 3) Build and deploy to Cloud Run

From the repo root:

```bash
gcloud builds submit ./backend --tag gcr.io/YOUR_PROJECT_ID/liveassist-backend

gcloud run deploy liveassist-backend \
  --image gcr.io/YOUR_PROJECT_ID/liveassist-backend \
  --allow-unauthenticated \
  --set-env-vars GEMINI_API_KEY=YOUR_KEY \
  --set-env-vars GCS_BUCKET_NAME=$BUCKET
```

After deploy, copy the Cloud Run URL (example):

`https://liveassist-backend-xxxxx-uc.a.run.app`

## 4) Point the frontend to Cloud Run (WebSocket URL)

In `frontend/src/hooks/useLiveAssist.ts`, set:

```ts
const WS_URL = 'wss://liveassist-backend-xxxxx-uc.a.run.app/ws/session';
```

## 5) Verify

- Health: `https://.../health`
- WebSocket: connect to `wss://.../ws/session`

## Notes / troubleshooting

- Cloud Run supports WebSockets; ensure you are using **`wss://`** (not `ws://`) on HTTPS URLs.
- The backend will still work without `GCS_BUCKET_NAME` (captures stay on local container FS).
- For production, prefer Secret Manager for `GEMINI_API_KEY`.

