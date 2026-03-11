# LiveAssist Pro v2

> Real-time AI technical guidance — Gemini Multimodal Live + Google GenAI SDK on Google Cloud

LiveAssist Pro is a **Live Agent** for the [Gemini Live Agent Challenge](https://geminiliveagentchallenge.devpost.com/).  
It watches what you are doing through the camera, listens to you, and speaks back in real time to walk you through technical tasks step‑by‑step.

It is designed to score highly on all three judging pillars:

- **Innovation & Multimodal UX**: Vision + voice + text, proactive safety alerts, HUD, and auto‑generated technical reports.
- **Technical Implementation & Agent Architecture**: Gemini Multimodal Live API over WebSockets, Google GenAI SDK for report refinement, Cloud Storage for proof‑of‑work, clean separation of backend/frontend.
- **Demo & Presentation**: Cloud‑hosted backend (Cloud Run), architecture diagram, and a reproducible setup for judges.

---

## Project Structure

```
liveassist-pro/
│
├── liveassist_pro.py          ← Standalone desktop script (no mobile needed)
│
├── backend/                   ← Python FastAPI server (bridges mobile ↔ Gemini)
│   ├── main.py                  WebSocket server + Gemini bridge
│   ├── agent_config.py          System instruction + tool declarations
│   ├── state_manager.py         Per-session task state
│   ├── function_handlers.py     search_manuals / capture / report tools
│   └── requirements.txt
│
└── frontend/                  ← React Native mobile app
    ├── App.tsx                  Root navigator
    ├── package.json
    └── src/
        ├── hooks/
        │   └── useLiveAssist.ts   WebSocket + media hook
        ├── screens/
        │   ├── AssistScreen.tsx   Main camera + HUD screen
        │   └── ReportScreen.tsx   Session report view
        └── components/
            ├── AlertBanner.tsx    Safety alert overlay
            ├── StepProgress.tsx   Step progress HUD
            └── Transcript.tsx     Live conversation log
```

---

## Option A: Standalone Desktop (Quickest Start)

Uses your laptop/desktop camera + mic directly.

```bash
pip install websockets opencv-python pyaudio numpy python-dotenv
export GEMINI_API_KEY="your_key_here"
python liveassist_pro.py
```

- **Q** in the camera window → quit
- Say **"I'm finished"** → generates session report

---

## Option B: Full Stack (Backend + React Native App)

### 1. Backend (FastAPI + Gemini Live + GenAI SDK + Google Cloud Storage)

```bash
cd backend
pip install -r requirements.txt

# Gemini API key — used by both the Live WebSocket API and the Google GenAI SDK
export GEMINI_API_KEY="your_key_here"

# Optional: Google Cloud Storage bucket for proof-of-work frames
# (If unset, captures are stored only on the local filesystem.)
export GCS_BUCKET_NAME="your-gcs-bucket-name"

uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Health check: `curl http://localhost:8000/health`

#### How Google Cloud is used

- **Google GenAI SDK (`google-genai`)** is used inside `generate_technical_report` to refine the raw Gemini‑Live tool summary into a polished, log‑ready report.
- **Google Cloud Storage (`google-cloud-storage`)** is used to mirror captured JPEG frames to a bucket (when `GCS_BUCKET_NAME` is set).  
  - The backend returns a Cloud URL for each capture so judges can click directly into proof‑of‑work assets hosted on GCP.

This satisfies the hackathon requirements:

1. Uses a **Gemini model** (Gemini Multimodal Live + Gemini 2.5 Flash via SDK).
2. Built with the **Google GenAI SDK**.
3. Uses at least one **Google Cloud service** (Cloud Storage, and is deployable on **Cloud Run**).

### 2. React Native Frontend (Expo Live HUD)

```bash
cd frontend
npm install

# iOS
npx pod-install ios
npx react-native run-ios

# Android
npx react-native run-android
```

**Important:** Update `WS_URL` in `src/hooks/useLiveAssist.ts`:
```ts
const WS_URL = 'ws://YOUR_LOCAL_IP:8000/ws/session';
//  e.g.      'ws://192.168.1.42:8000/ws/session'
```

When you run the app you get:

- Full‑screen **camera view** streaming 1 JPEG frame/sec to Gemini Live.
- A **top HUD** (`StepProgress`) showing task name, step count, hazard badges, and whether the agent is currently speaking.
- A bottom **multimodal control panel**:
  - Task name, product/model, and total steps — sent to the backend via `initSession(...)` so Gemini has precise context.
  - Scrollable **transcript** with user/agent/system messages.
  - Text box to interrupt / steer the agent in natural language.
- A red **STOP overlay** (`AlertBanner`) whenever the agent emits a safety‑critical message.
- A **Technical Report screen** (`ReportScreen`) with stats (steps, frames, alerts, captures) and a refined summary from the Google GenAI SDK.

---

## WebSocket Message Protocol

### Client → Backend
| type          | payload                                |
|---------------|----------------------------------------|
| `init`        | `{ task, product, total_steps }`       |
| `video_frame` | `{ data: base64_jpeg }`                |
| `audio_chunk` | `{ data: base64_pcm_16k }`             |
| `text`        | `{ content: string }`                  |
| `set_step`    | `{ step: number }`                     |

### Backend → Client
| type             | payload                                      |
|------------------|----------------------------------------------|
| `ready`          | `{ session_id, message }`                    |
| `audio_response` | `{ mime_type, data: base64_pcm_24k }`        |
| `text_response`  | `{ content }`                                |
| `state_update`   | `{ state: SessionState }`                    |
| `alert`          | `{ severity: "high", content, timestamp }`   |
| `capture_saved`  | `{ filename, label, url }`                   |
| `report`         | `{ report: TechnicalReport }`                |

---

## The Agent's Core Directives

1. **Proactive Vision** — Interrupts if it sees you about to make a mistake
2. **Safety First** — "STOP" command on any hazard detection
3. **Step Precision** — Confirms each step before moving to the next
4. **Spatial Language** — "Blue wire on your left", "Bottom-right screw"
5. **Concise Guidance** — Max 25 words per response
6. **Report on Finish** — Say "I'm finished" to generate a PDF-ready report

---

## Tools the Agent Can Call

| Tool | Trigger | Action |
|------|---------|--------|
| `search_manuals` | Needs a spec/schematic | Searches ManualsLib + iFixit |
| `capture_proof_of_work` | After each milestone | Saves timestamped JPEG frame |
| `generate_technical_report` | User says "I'm finished" | Produces structured session report |

---

## Audio Spec

| Direction | Format | Rate | Channels |
|-----------|--------|------|----------|
| Input (mic → Gemini) | PCM 16-bit | 16 000 Hz | Mono |
| Output (Gemini → speaker) | PCM 16-bit | 24 000 Hz | Mono |

---

## Cloud Run deployment (for judges)

You can run the backend locally, but for the hackathon we recommend deploying it to **Cloud Run** so the mobile app and your demo video hit a public GCP endpoint.

Minimal example:

1. **Dockerfile** (in `backend/`, example)

   ```dockerfile
   FROM python:3.11-slim

   WORKDIR /app
   COPY requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt

   COPY . .
   ENV PORT=8000
   CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
   ```

2. **Build & deploy**

   ```bash
   gcloud builds submit --tag gcr.io/PROJECT_ID/liveassist-backend ./backend

   gcloud run deploy liveassist-backend \
     --image gcr.io/PROJECT_ID/liveassist-backend \
     --platform managed \
     --region YOUR_REGION \
     --allow-unauthenticated \
     --set-env-vars "GEMINI_API_KEY=YOUR_KEY,GCS_BUCKET_NAME=your-gcs-bucket"
   ```

3. Point `WS_URL` in `useLiveAssist.ts` at the Cloud Run URL:

   ```ts
   const WS_URL = 'wss://liveassist-backend-xxxxxx-uc.a.run.app/ws/session';
   ```

This gives you:

- Proof that the **agent backend is running on Google Cloud** (Cloud Run).
- Code that shows **real use of Google Cloud services** (Cloud Storage).
- A clean story for the architecture diagram and demo video.

