"""
LiveAssist Pro — Python Backend
FastAPI + WebSockets bridging the React Native app ↔ Gemini Multimodal Live API.

Run:
    pip install -r requirements.txt
    export GEMINI_API_KEY=your_key
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import asyncio
import base64
import json
import logging
import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import websockets
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from agent_config import SYSTEM_INSTRUCTION, TOOLS_DECLARATION
from function_handlers import handle_function_call
from state_manager import SessionStateManager

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("liveassist.backend")

# ─── Config ───────────────────────────────────────────────────────────────────
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "YOUR_API_KEY_HERE")
GEMINI_WS_URL  = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1alpha.MultimodalLiveService.Session"
    f"?key={GEMINI_API_KEY}"
)
MODEL = "models/gemini-2.0-flash-exp"

CAPTURES_DIR = Path("captures")
CAPTURES_DIR.mkdir(exist_ok=True)

# ─── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(title="LiveAssist Pro API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve captured frames as static files
app.mount("/captures", StaticFiles(directory="captures"), name="captures")

# Active sessions
active_sessions: dict[str, SessionStateManager] = {}

# ─── Safety keywords for proactive alert injection ────────────────────────────
SAFETY_KEYWORDS = {
    "stop", "danger", "warning", "hazard", "careful", "caution",
    "electric", "shock", "sharp", "do not", "don't", "wrong",
    "incorrect", "halt", "risk", "smoke", "fire", "burn",
}


# ──────────────────────────────────────────────────────────────────────────────
# REST endpoints
# ──────────────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "active_sessions": len(active_sessions)}


@app.get("/sessions")
async def list_sessions():
    return [s.to_dict() for s in active_sessions.values()]


@app.get("/session/{session_id}")
async def get_session(session_id: str):
    s = active_sessions.get(session_id)
    return s.to_dict() if s else JSONResponse({"error": "not found"}, status_code=404)


@app.get("/captures")
async def list_captures():
    files = sorted(CAPTURES_DIR.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"filename": f.name, "url": f"/captures/{f.name}",
             "size_bytes": f.stat().st_size, "ts": f.stat().st_mtime} for f in files[:50]]


# ──────────────────────────────────────────────────────────────────────────────
# Primary WebSocket endpoint  (consumed by the React Native / web app)
# ──────────────────────────────────────────────────────────────────────────────
@app.websocket("/ws/session")
async def ws_session(client_ws: WebSocket):
    """
    Message protocol (client → server):
      { "type": "video_frame",  "data": "<base64 JPEG>" }
      { "type": "audio_chunk",  "data": "<base64 PCM 16k>" }
      { "type": "text",         "content": "..." }
      { "type": "set_step",     "step": N }
      { "type": "init",         "task": "...", "product": "...", "total_steps": N }

    Message protocol (server → client):
      { "type": "ready",          "session_id": "...", "message": "..." }
      { "type": "audio_response", "mime_type": "audio/pcm", "data": "<b64>" }
      { "type": "text_response",  "content": "..." }
      { "type": "state_update",   "state": { ... } }
      { "type": "alert",          "severity": "high", "content": "..." }
      { "type": "report",         "report": { ... } }
      { "type": "capture_saved",  "filename": "...", "label": "..." }
    """
    await client_ws.accept()
    session_id = str(uuid.uuid4())
    state = SessionStateManager(session_id)
    active_sessions[session_id] = state
    log.info("Session %s opened", session_id)

    try:
        await _run_session(client_ws, state)
    except WebSocketDisconnect:
        log.info("Session %s disconnected", session_id)
    except Exception as e:
        log.exception("Session %s error: %s", session_id, e)
    finally:
        active_sessions.pop(session_id, None)
        log.info("Session %s cleaned up", session_id)


async def _run_session(client_ws: WebSocket, state: SessionStateManager):
    """Open Gemini WS, send setup, then bridge both directions concurrently."""
    async with websockets.connect(
        GEMINI_WS_URL,
        ping_interval=20,
        ping_timeout=10,
        max_size=10 * 1024 * 1024,
    ) as gemini_ws:
        log.info("[%s] Gemini WS connected", state.session_id)

        # ── Send setup ─────────────────────────────────────────────────────────
        await gemini_ws.send(json.dumps(_build_setup_payload(state)))

        # Wait for setupComplete ACK from Gemini
        raw = await gemini_ws.recv()
        msg = json.loads(raw)
        if "setupComplete" in msg:
            log.info("[%s] Gemini setup complete", state.session_id)

        # ── Notify client ──────────────────────────────────────────────────────
        await client_ws.send_json({
            "type": "ready",
            "session_id": state.session_id,
            "message": "LiveAssist Pro is active. Show me what you're working on.",
        })

        # ── Bridge both directions concurrently ────────────────────────────────
        await asyncio.gather(
            _client_to_gemini(client_ws, gemini_ws, state),
            _gemini_to_client(gemini_ws, client_ws, state),
        )


# ── Direction 1: Client → Gemini ──────────────────────────────────────────────
async def _client_to_gemini(client_ws: WebSocket, gemini_ws, state: SessionStateManager):
    async for raw in client_ws.iter_text():
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            continue

        t = msg.get("type")

        # Init message — set task context before first frame
        if t == "init":
            state.task_description = msg.get("task", state.task_description)
            state.product_name     = msg.get("product", state.product_name)
            state.total_steps      = msg.get("total_steps", state.total_steps)
            log.info("[%s] Task init: %s", state.session_id, state.task_description)

        # Video frame (base64 JPEG) — throttled to 1 fps on client side
        elif t == "video_frame":
            b64 = msg.get("data", "")
            state.last_frame_b64 = b64
            state.frame_count   += 1

            # Server-side guard: max 1 frame/sec forwarded to Gemini
            now = time.monotonic()
            if now - state.last_frame_sent_ts < 1.0:
                continue
            state.last_frame_sent_ts = now

            await gemini_ws.send(json.dumps({
                "realtime_input": {
                    "media_chunks": [{"mime_type": "image/jpeg", "data": b64}]
                }
            }))

        # Audio chunk (base64 PCM 16 kHz mono)
        elif t == "audio_chunk":
            await gemini_ws.send(json.dumps({
                "realtime_input": {
                    "media_chunks": [{"mime_type": "audio/pcm;rate=16000", "data": msg.get("data", "")}]
                }
            }))

        # Text message
        elif t == "text":
            await gemini_ws.send(json.dumps({
                "client_content": {
                    "turns": [{"role": "user", "parts": [{"text": msg.get("content", "")}]}],
                    "turn_complete": True,
                }
            }))

        # Manual step override from UI
        elif t == "set_step":
            state.current_step = msg.get("step", state.current_step)
            await client_ws.send_json({"type": "state_update", "state": state.to_dict()})


# ── Direction 2: Gemini → Client ──────────────────────────────────────────────
async def _gemini_to_client(gemini_ws, client_ws: WebSocket, state: SessionStateManager):
    async for raw in gemini_ws:
        try:
            resp = json.loads(raw)
        except json.JSONDecodeError:
            continue

        # ── Audio + text responses ─────────────────────────────────────────────
        if "serverContent" in resp:
            sc    = resp["serverContent"]
            parts = sc.get("modelTurn", {}).get("parts", [])

            for part in parts:
                # Audio PCM from Gemini (24 kHz)
                if "inlineData" in part:
                    await client_ws.send_json({
                        "type":      "audio_response",
                        "mime_type": part["inlineData"].get("mimeType", "audio/pcm"),
                        "data":      part["inlineData"].get("data", ""),
                    })

                # Text transcript
                elif "text" in part:
                    text = part["text"].strip()
                    if not text:
                        continue
                    await client_ws.send_json({"type": "text_response", "content": text})

                    # Proactive safety alert injection
                    lower = text.lower()
                    if any(kw in lower for kw in SAFETY_KEYWORDS):
                        await client_ws.send_json({
                            "type":      "alert",
                            "severity":  "high",
                            "content":   text,
                            "timestamp": datetime.utcnow().isoformat(),
                        })
                        state.alert_count += 1

            if sc.get("turnComplete"):
                await client_ws.send_json({"type": "state_update", "state": state.to_dict()})

        # ── Function / Tool calls ──────────────────────────────────────────────
        elif "toolCall" in resp:
            tool_responses = []

            for fc in resp["toolCall"].get("functionCalls", []):
                fn_name = fc.get("name")
                fn_args = fc.get("args", {})
                fn_id   = fc.get("id")
                log.info("[%s] Tool call: %s(%s)", state.session_id, fn_name, fn_args)

                result = await handle_function_call(fn_name, fn_args, state)

                # Push special events back to the client
                if fn_name == "capture_proof_of_work" and result.get("status") == "ok":
                    await client_ws.send_json({
                        "type": "capture_saved",
                        "filename": result["filename"],
                        "label": result["label"],
                        # Prefer the Google Cloud Storage URL when available so
                        # judges can click straight into cloud-hosted proof.
                        "url": result.get("gcs_url") or f"/captures/{result['filename']}",
                    })

                if fn_name == "generate_technical_report" and result.get("status") == "ok":
                    await client_ws.send_json({
                        "type": "report",
                        "report": result["report"],
                    })

                tool_responses.append({
                    "id": fn_id, "name": fn_name,
                    "response": {"output": result},
                })

            await gemini_ws.send(json.dumps({
                "tool_response": {"function_responses": tool_responses}
            }))

        elif "setupComplete" in resp:
            pass  # already handled above

        elif "usageMetadata" in resp:
            log.debug("[%s] Usage: %s", state.session_id, resp["usageMetadata"])


# ─── Gemini setup payload ─────────────────────────────────────────────────────
def _build_setup_payload(state: SessionStateManager) -> dict[str, Any]:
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
            "system_instruction": {
                "parts": [{"text": state.format_system_context(SYSTEM_INSTRUCTION)}]
            },
            "tools": TOOLS_DECLARATION,
        }
    }
