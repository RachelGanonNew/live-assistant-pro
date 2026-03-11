"""
╔══════════════════════════════════════════════════════════════════════════════╗
║              LiveAssist Pro — Gemini 2.0 Flash Multimodal Live               ║
║                  Standalone Desktop Script  (v2 — full system prompt)        ║
╚══════════════════════════════════════════════════════════════════════════════╝

INSTALL:
    pip install websockets opencv-python pyaudio numpy python-dotenv

RUN:
    export GEMINI_API_KEY="your_key_here"
    python liveassist_pro.py
"""

import asyncio
import base64
import json
import logging
import os
import queue
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import cv2
import numpy as np
import pyaudio
import websockets
from dotenv import load_dotenv

load_dotenv()

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)-8s]  %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("liveassist")
logging.getLogger("websockets").setLevel(logging.WARNING)

# ─── Config ───────────────────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "YOUR_API_KEY_HERE")
GEMINI_WS_URL  = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1alpha.MultimodalLiveService.Session"
    f"?key={GEMINI_API_KEY}"
)
MODEL = "models/gemini-2.0-flash-exp"

MIC_SAMPLE_RATE  = 16_000
MIC_CHANNELS     = 1
MIC_FORMAT       = pyaudio.paInt16
MIC_CHUNK_FRAMES = 512

SPK_SAMPLE_RATE  = 24_000
SPK_CHANNELS     = 1
SPK_FORMAT       = pyaudio.paInt16
SPK_CHUNK_FRAMES = 1024

CAMERA_INDEX     = 0
FRAME_WIDTH      = 640
FRAME_HEIGHT     = 480
FRAME_JPEG_QUALITY = 75
FRAMES_PER_SECOND  = 1.0

# ─── System Instruction (the "brain" of LiveAssist Pro) ──────────────────────
SYSTEM_INSTRUCTION = """
You are "LiveAssist Pro," a high-precision technical support agent.
Your primary interface is a real-time video and audio stream.
You help users perform physical tasks like repairs, installations, and
technical troubleshooting by "watching" their actions and providing verbal guidance.

CORE DIRECTIVES:

1. PROACTIVE VISION
   Constantly analyze the video frames. Do NOT wait for the user to ask
   "What do I do next?" If you see they are stuck, holding the wrong tool,
   or about to make a mistake — intervene immediately and politely.

2. SAFETY FIRST
   If you detect a potential hazard (exposed wires, smoke, incorrect use
   of power tools, unstable surfaces) — stop the user IMMEDIATELY with a
   clear "STOP" command and explain the risk in one sentence.
   Never proceed past a hazard until it is resolved.

3. STEP-BY-STEP PRECISION
   Break down complex tasks into small, manageable steps.
   Confirm completion of one step before moving to the next.
   Example: "I see the screw is out. Now, gently lift the plastic cover."

4. SPATIAL AWARENESS
   Always use directional language relative to the user's view:
   "The blue wire on your left", "The screw at the bottom-right corner",
   "Rotate clockwise from your perspective", "On the underside of the panel."

5. TECHNICAL CONCISENESS
   Keep verbal responses short and functional. The user is working with
   their hands — they need quick, clear instructions, not long explanations.
   Maximum 25 words per response unless safety requires more detail.

OPERATIONAL STYLE:
• Tone: Professional, calm, and encouraging.
• If unsure about a visual detail, ask: "Move the camera closer" — never guess.
• Confirmation: Always acknowledge successful actions.
  Examples: "Perfect, that's seated correctly now."
            "Good — panel is off. Moving to step 4."
• Error Recovery: Never blame the user. Say "Easy mistake — let's back up."
• Escalation: If task exceeds safe DIY scope, advise contacting a professional.

TOOL USAGE:
• Call generate_technical_report when the user says "I'm finished" or "I'm done."
""".strip()

# ─── Tool Declarations ────────────────────────────────────────────────────────
TOOLS_DECLARATION = [
    {
        "function_declarations": [
            {
                "name": "generate_technical_report",
                "description": "Generate a session report when user says 'I'm finished'.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "summary": {"type": "STRING"},
                        "hazards_detected": {"type": "ARRAY", "items": {"type": "STRING"}},
                        "steps_completed":  {"type": "INTEGER"},
                        "overall_status":   {
                            "type": "STRING",
                            "enum": ["completed", "completed_with_issues", "incomplete", "aborted"],
                        },
                    },
                    "required": ["summary", "overall_status"],
                },
            }
        ]
    }
]


# ─── Session State ────────────────────────────────────────────────────────────
@dataclass
class SessionState:
    started_at: str       = field(default_factory=lambda: datetime.now().isoformat())
    current_step: int     = 0
    hazards: list         = field(default_factory=list)
    actions: list         = field(default_factory=list)
    alert_count: int      = 0
    frames_sent: int      = 0
    audio_chunks_sent: int = 0
    session_active: bool  = True

    def log_hazard(self, h: str):
        self.hazards.append(f"[{datetime.now().strftime('%H:%M:%S')}] {h}")
        self.alert_count += 1
        log.warning("⚠️  HAZARD: %s", h[:80])


# ─── Report function ──────────────────────────────────────────────────────────
def generate_technical_report(
    summary: str,
    hazards_detected: list = None,
    steps_completed: int = 0,
    overall_status: str = "completed",
    state: SessionState = None,
) -> dict:
    border = "═" * 62
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    print(f"\n{border}")
    print("  📋  LIVEASSIST PRO — TECHNICAL SESSION REPORT")
    print(border)
    print(f"  Generated  : {ts}")
    print(f"  Status     : {overall_status.upper().replace('_',' ')}")
    if steps_completed:
        print(f"  Steps done : {steps_completed}")
    print()
    print("  SUMMARY")
    print("  " + "─" * 58)
    # Word-wrap at 58 chars
    words, line = summary.split(), []
    for w in words:
        if sum(len(x)+1 for x in line)+len(w) > 58:
            print("  " + " ".join(line)); line = [w]
        else:
            line.append(w)
    if line: print("  " + " ".join(line))

    if hazards_detected:
        print()
        print("  ⚠️  HAZARDS DETECTED")
        print("  " + "─" * 58)
        for h in hazards_detected:
            print(f"  • {h}")

    if state:
        print()
        print("  SESSION STATS")
        print("  " + "─" * 58)
        print(f"  Frames analysed : {state.frames_sent}")
        print(f"  Alerts raised   : {state.alert_count}")
        print(f"  Session start   : {state.started_at}")

    print(border + "\n")
    return {"status": "ok", "generated_at": ts}


# ─── GeminiLiveAgent ──────────────────────────────────────────────────────────
class GeminiLiveAgent:
    """
    ┌──────────────┐  base64 JPEG  ┌──────────────────────┐
    │ OpenCV cam   │ ────────────▶ │                      │
    └──────────────┘               │  Gemini 2.0 Flash    │
    ┌──────────────┐  PCM 16k     │  Multimodal Live WS  │
    │ PyAudio mic  │ ────────────▶ │                      │
    └──────────────┘               │                      │
    ┌──────────────┐  PCM 24k     │                      │
    │ PyAudio spk  │ ◀──────────── │                      │
    └──────────────┘               └──────────────────────┘
    """

    def __init__(self):
        self.state           = SessionState()
        self.pa              = pyaudio.PyAudio()
        self.video_queue: queue.Queue = queue.Queue(maxsize=4)
        self.audio_in_queue: queue.Queue = queue.Queue(maxsize=32)
        self.audio_out_queue: queue.Queue = queue.Queue(maxsize=128)
        self._stop            = threading.Event()
        self._ws              = None

    # ── Video thread ──────────────────────────────────────────────────────────
    def _video_thread_fn(self):
        cap = cv2.VideoCapture(CAMERA_INDEX)
        if not cap.isOpened():
            log.error("Cannot open camera %d", CAMERA_INDEX)
            self._stop.set(); return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
        log.info("📷  Camera open")

        interval = 1.0 / FRAMES_PER_SECOND
        enc_params = [int(cv2.IMWRITE_JPEG_QUALITY), FRAME_JPEG_QUALITY]

        while not self._stop.is_set():
            t0 = time.monotonic()
            ret, frame = cap.read()
            if not ret: time.sleep(0.1); continue

            ok, buf = cv2.imencode(".jpg", frame, enc_params)
            if ok:
                b64 = base64.b64encode(buf.tobytes()).decode()
                try:
                    self.video_queue.put_nowait(b64)
                    self.state.frames_sent += 1
                except queue.Full:
                    pass

            # Local preview
            cv2.putText(frame, f"LiveAssist Pro [LIVE]  Step {self.state.current_step}",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 255, 100), 2)
            if self.state.hazards:
                cv2.putText(frame, f"⚠ {self.state.alert_count} alert(s)",
                            (10, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 60, 255), 2)
            cv2.imshow("LiveAssist Pro", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                log.info("User pressed Q"); self._stop.set()

            time.sleep(max(0.0, interval - (time.monotonic() - t0)))

        cap.release(); cv2.destroyAllWindows()
        log.info("📷  Camera closed")

    # ── Mic thread ────────────────────────────────────────────────────────────
    def _mic_thread_fn(self):
        try:
            stream = self.pa.open(rate=MIC_SAMPLE_RATE, channels=MIC_CHANNELS,
                                  format=MIC_FORMAT, input=True,
                                  frames_per_buffer=MIC_CHUNK_FRAMES)
        except OSError as e:
            log.error("Cannot open mic: %s", e); return

        log.info("🎙  Mic open")
        while not self._stop.is_set():
            try:
                pcm = stream.read(MIC_CHUNK_FRAMES, exception_on_overflow=False)
                b64 = base64.b64encode(pcm).decode()
                try:
                    self.audio_in_queue.put_nowait(b64)
                    self.state.audio_chunks_sent += 1
                except queue.Full:
                    pass
            except OSError:
                continue
        stream.stop_stream(); stream.close()
        log.info("🎙  Mic closed")

    # ── Speaker thread ────────────────────────────────────────────────────────
    def _spk_thread_fn(self):
        try:
            stream = self.pa.open(rate=SPK_SAMPLE_RATE, channels=SPK_CHANNELS,
                                  format=SPK_FORMAT, output=True,
                                  frames_per_buffer=SPK_CHUNK_FRAMES)
        except OSError as e:
            log.error("Cannot open speaker: %s", e); return

        log.info("🔊  Speaker open")
        while not self._stop.is_set():
            try:
                pcm = self.audio_out_queue.get(timeout=0.05)
                stream.write(pcm)
            except queue.Empty:
                continue
            except OSError as e:
                log.warning("Speaker error: %s", e)
        stream.stop_stream(); stream.close()
        log.info("🔊  Speaker closed")

    # ── Async: send video ─────────────────────────────────────────────────────
    async def _send_video(self, ws):
        """
        Dequeues JPEG frames and sends them as Gemini realtime_input.
        Format: { "realtime_input": { "media_chunks": [{ "mime_type": "image/jpeg", "data": b64 }] } }
        """
        while not self._stop.is_set():
            try:
                b64 = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: self.video_queue.get(timeout=0.1))
            except queue.Empty:
                continue
            try:
                await ws.send(json.dumps({
                    "realtime_input": {
                        "media_chunks": [{"mime_type": "image/jpeg", "data": b64}]
                    }
                }))
            except websockets.exceptions.ConnectionClosed:
                break

    # ── Async: send audio ─────────────────────────────────────────────────────
    async def _send_audio(self, ws):
        """
        Dequeues PCM chunks and sends them as Gemini realtime_input.
        Format: { "realtime_input": { "media_chunks": [{ "mime_type": "audio/pcm;rate=16000", "data": b64 }] } }
        """
        while not self._stop.is_set():
            try:
                b64 = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: self.audio_in_queue.get(timeout=0.05))
            except queue.Empty:
                continue
            try:
                await ws.send(json.dumps({
                    "realtime_input": {
                        "media_chunks": [{"mime_type": "audio/pcm;rate=16000", "data": b64}]
                    }
                }))
            except websockets.exceptions.ConnectionClosed:
                break

    # ── Async: receive responses ──────────────────────────────────────────────
    async def _receive(self, ws):
        SAFETY_KW = {"stop","danger","warning","hazard","careful","caution",
                     "wrong","incorrect","smoke","fire","don't","do not"}
        async for raw in ws:
            if self._stop.is_set(): break
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            # ── Audio + text responses ────────────────────────────────────────
            if "serverContent" in msg:
                for part in msg["serverContent"].get("modelTurn", {}).get("parts", []):
                    if "inlineData" in part:
                        # PCM audio from Gemini (24 kHz) → speaker queue
                        pcm = base64.b64decode(part["inlineData"].get("data", ""))
                        chunk = SPK_CHUNK_FRAMES * 2
                        for i in range(0, len(pcm), chunk):
                            try: self.audio_out_queue.put_nowait(pcm[i:i+chunk])
                            except queue.Full: pass

                    elif "text" in part:
                        text = part["text"].strip()
                        if text:
                            print(f"\n  🤖  {text}")
                            if any(kw in text.lower() for kw in SAFETY_KW):
                                self.state.log_hazard(text[:120])

            # ── Function call ─────────────────────────────────────────────────
            elif "toolCall" in msg:
                responses = []
                for fc in msg["toolCall"].get("functionCalls", []):
                    fn, args, fid = fc.get("name"), fc.get("args",{}), fc.get("id")
                    log.info("🔧 Tool: %s(%s)", fn, args)
                    if fn == "generate_technical_report":
                        result = generate_technical_report(
                            summary          = args.get("summary",""),
                            hazards_detected = args.get("hazards_detected",[]),
                            steps_completed  = args.get("steps_completed", self.state.current_step),
                            overall_status   = args.get("overall_status","completed"),
                            state            = self.state,
                        )
                    else:
                        result = {"error": f"Unknown function: {fn}"}
                    responses.append({"id": fid, "name": fn, "response": {"output": result}})
                await ws.send(json.dumps({"tool_response": {"function_responses": responses}}))

            elif "setupComplete" in msg:
                log.info("✅  Gemini ready")
                print("\n" + "─"*60)
                print("  LiveAssist Pro is active.")
                print("  Point the camera at your work area and start talking.")
                print("  Say 'I'm finished' to generate the session report.")
                print("  Press Q in the camera window to quit.")
                print("─"*60 + "\n")

    # ── Setup payload ─────────────────────────────────────────────────────────
    def _setup_payload(self) -> dict:
        return {
            "setup": {
                "model": MODEL,
                "generation_config": {
                    "response_modalities": ["AUDIO", "TEXT"],
                    "speech_config": {
                        "voice_config": {
                            "prebuilt_voice_config": {"voice_name": "Charon"}
                        }
                    },
                    "temperature": 0.3,
                },
                "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                "tools": TOOLS_DECLARATION,
            }
        }

    # ── Run ───────────────────────────────────────────────────────────────────
    async def run(self):
        for target, name in [
            (self._video_thread_fn, "video"),
            (self._mic_thread_fn,   "mic"),
            (self._spk_thread_fn,   "speaker"),
        ]:
            threading.Thread(target=target, name=name, daemon=True).start()

        log.info("🔗  Connecting to Gemini…")
        try:
            async with websockets.connect(
                GEMINI_WS_URL, ping_interval=20, ping_timeout=15, max_size=10*1024*1024
            ) as ws:
                self._ws = ws
                await ws.send(json.dumps(self._setup_payload()))
                log.info("📤  Setup sent")
                try:
                    await asyncio.gather(
                        self._send_video(ws),
                        self._send_audio(ws),
                        self._receive(ws),
                    )
                except websockets.exceptions.ConnectionClosedOK:
                    log.info("Connection closed cleanly.")
        except Exception as e:
            log.error("Connection failed: %s", e)
        finally:
            self._cleanup()

    def _cleanup(self):
        self._stop.set()
        print("\n" + "═"*62)
        print("  SESSION COMPLETE")
        print("═"*62)
        print(f"  Frames sent    : {self.state.frames_sent}")
        print(f"  Audio chunks   : {self.state.audio_chunks_sent}")
        print(f"  Alerts raised  : {self.state.alert_count}")
        print(f"  Started at     : {self.state.started_at}")
        print("═"*62 + "\n")
        self.pa.terminate()
        cv2.destroyAllWindows()


# ─── Entry Point ─────────────────────────────────────────────────────────────
def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║            LiveAssist Pro  v2 — Gemini 2.0 Flash             ║
║         Real-time Multimodal Technical Guidance Agent        ║
╚══════════════════════════════════════════════════════════════╝
""")
    if GEMINI_API_KEY in ("YOUR_API_KEY_HERE", "", None):
        log.error("GEMINI_API_KEY not set. Export it or add to .env")
        sys.exit(1)

    agent = GeminiLiveAgent()
    try:
        asyncio.run(agent.run())
    except KeyboardInterrupt:
        print("\n  👋  Interrupted.")
        agent._stop.set()


if __name__ == "__main__":
    main()
