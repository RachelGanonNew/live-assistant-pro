# LiveAssist Pro  v2

> Real-time AI technical guidance — Gemini 2.0 Flash Multimodal Live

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

### 1. Backend

```bash
cd backend
pip install -r requirements.txt
export GEMINI_API_KEY="your_key_here"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Health check: `curl http://localhost:8000/health`

### 2. React Native Frontend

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
# live-assistant-pro
