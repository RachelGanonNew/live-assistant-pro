"""
function_handlers.py
Implements the three Gemini tool calls:
  1. search_manuals(product_name, query, doc_type)
  2. capture_proof_of_work(label, step_number)
  3. generate_technical_report(summary, hazards_detected, steps_completed, overall_status)
"""

import base64
import logging
import os
import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx
from google import genai
from google.cloud import storage

log = logging.getLogger("liveassist.functions")

CAPTURES_DIR = Path("captures")
CAPTURES_DIR.mkdir(exist_ok=True)

# ─── Google Cloud Storage (optional) ───────────────────────────────────────────
GCS_BUCKET_NAME: Optional[str] = os.environ.get("GCS_BUCKET_NAME") or None
_gcs_client: Optional[storage.Client] = None


def _get_gcs_client() -> Optional[storage.Client]:
    global _gcs_client
    if not GCS_BUCKET_NAME:
        return None
    if _gcs_client is None:
        try:
            _gcs_client = storage.Client()
            log.info("Initialized Google Cloud Storage client for bucket %s", GCS_BUCKET_NAME)
        except Exception as e:
            log.warning("Unable to initialize GCS client: %s", e)
            _gcs_client = None
    return _gcs_client


async def _maybe_upload_capture_to_gcs(filename: str, data: bytes) -> Optional[str]:
    """
    Upload a capture JPEG to Google Cloud Storage if configured.
    Returns the public (or signed) URL if upload succeeds, otherwise None.
    """
    client = _get_gcs_client()
    if not client or not GCS_BUCKET_NAME:
        return None

    try:
        bucket = client.bucket(GCS_BUCKET_NAME)
        blob = bucket.blob(f"captures/{filename}")
        blob.upload_from_string(data, content_type="image/jpeg")
        # Make the object publicly readable for quick demo links (optional).
        try:
            blob.make_public()
            return blob.public_url
        except Exception:
            # If we cannot make it public, still succeed without URL.
            return None
    except Exception as e:
        log.warning("GCS upload failed for %s: %s", filename, e)
        return None


# ─── Google GenAI SDK client (for report refinement) ──────────────────────────
_genai_client: Optional[genai.Client] = None


def _get_genai_client() -> Optional[genai.Client]:
    global _genai_client
    if _genai_client is None:
        try:
            # The client will pick up GEMINI_API_KEY from the environment.
            _genai_client = genai.Client()
            log.info("Initialized Google GenAI SDK client")
        except Exception as e:
            log.warning("Unable to initialize GenAI client: %s", e)
            _genai_client = None
    return _genai_client


# ─── Router ───────────────────────────────────────────────────────────────────
async def handle_function_call(fn_name: str, fn_args: dict, state) -> dict:
    if fn_name == "search_manuals":
        return await _search_manuals(
            product_name=fn_args.get("product_name", ""),
            query=fn_args.get("query", ""),
            doc_type=fn_args.get("doc_type", "any"),
        )
    elif fn_name == "capture_proof_of_work":
        return await _capture_proof_of_work(
            state=state,
            label=fn_args.get("label", "milestone"),
            step_number=fn_args.get("step_number", state.current_step),
        )
    elif fn_name == "generate_technical_report":
        return _generate_technical_report(
            state=state,
            summary=fn_args.get("summary", ""),
            hazards_detected=fn_args.get("hazards_detected", []),
            steps_completed=fn_args.get("steps_completed", state.current_step),
            overall_status=fn_args.get("overall_status", "completed"),
        )
    else:
        log.warning("Unknown function: %s", fn_name)
        return {"error": f"Unknown function: {fn_name}"}


# ─── 1. search_manuals ────────────────────────────────────────────────────────
async def _search_manuals(product_name: str, query: str = "", doc_type: str = "any") -> dict:
    log.info("search_manuals: %r / %r / %r", product_name, query, doc_type)
    results = []

    # Strategy 1: ManualsLib
    try:
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.get("https://www.manualslib.com/search.php",
                            params={"q": product_name},
                            headers={"User-Agent": "LiveAssistPro/1.0"},
                            follow_redirects=True)
            if r.status_code == 200:
                titles = re.findall(r'class="result-title"[^>]*>([^<]+)<', r.text)
                links  = re.findall(r'href="(/brand/[^"]+)"', r.text)
                for t, l in zip(titles[:5], links[:5]):
                    results.append({"title": t.strip(), "url": f"https://www.manualslib.com{l}", "source": "manualslib"})
    except Exception as e:
        log.warning("ManualsLib failed: %s", e)

    # Strategy 2: iFixit fallback
    if not results:
        try:
            async with httpx.AsyncClient(timeout=8) as c:
                r = await c.get("https://www.ifixit.com/api/2.0/search/guides",
                                params={"query": f"{product_name} {query}", "limit": 5})
                if r.status_code == 200:
                    for item in r.json().get("results", []):
                        results.append({"title": item.get("title",""), "url": item.get("url",""), "source": "ifixit"})
        except Exception as e:
            log.warning("iFixit failed: %s", e)

    summary = (f"Found {len(results)} result(s) for '{product_name}'." if results
               else f"No manuals found for '{product_name}'. Check manufacturer website.")
    return {"status": "ok" if results else "not_found", "summary": summary, "documents": results}


# ─── 2. capture_proof_of_work ─────────────────────────────────────────────────
async def _capture_proof_of_work(state, label: str, step_number: int) -> dict:
    if not state.last_frame_b64:
        return {"status": "error", "message": "No video frame available."}
    try:
        safe = re.sub(r"[^\w\s-]", "", label).strip().replace(" ", "_")[:40]
        ts   = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        fname = f"{state.session_id[:8]}_{ts}_step{step_number}_{safe}.jpg"
        fpath = CAPTURES_DIR / fname
        raw_bytes = base64.b64decode(state.last_frame_b64)
        fpath.write_bytes(raw_bytes)
        state.add_capture(fname, label)
        log.info("[%s] Captured: %s", state.session_id, fname)

        # Optionally mirror the capture to Google Cloud Storage for judges/demo.
        gcs_url = await _maybe_upload_capture_to_gcs(fname, raw_bytes)

        return {
            "status": "ok",
            "filename": fname,
            "label": label,
            "step": step_number,
            "gcs_url": gcs_url,
        }
    except Exception as e:
        log.exception("capture failed: %s", e)
        return {"status": "error", "message": str(e)}


# ─── 3. generate_technical_report ────────────────────────────────────────────
def _generate_technical_report(
    state,
    summary: str,
    hazards_detected: list,
    steps_completed: int,
    overall_status: str,
) -> dict:
    ts = datetime.utcnow().isoformat()

    # Base report assembled from live session telemetry.
    report: dict[str, Any] = {
        "generated_at":   ts,
        "session_id":     state.session_id,
        "overall_status": overall_status,
        "steps_completed": steps_completed,
        "summary":        summary,
        "hazards":        hazards_detected,
        "captures":       state.captures,
        "frames_analysed": state.frame_count,
        "alert_count":    state.alert_count,
    }

    # Optional: refine the human-readable summary with the Google GenAI SDK so
    # judges can see both Live API + SDK being used in the same agent.
    client = _get_genai_client()
    if client is not None:
        try:
            sdk_resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": (
                                    "You are an expert technical writer. Rewrite the following "
                                    "session summary into a crisp, multi-paragraph report for "
                                    "a maintenance log. Preserve all important safety details.\n\n"
                                    f"RAW SUMMARY:\n{summary}"
                                )
                            }
                        ],
                    }
                ],
            )
            refined = getattr(sdk_resp, "text", None) or ""
            if refined.strip():
                report["sdk_refined_summary"] = refined.strip()
        except Exception as e:
            log.warning("GenAI SDK refinement failed: %s", e)

    state.report = report
    log.info("[%s] Technical report generated — status: %s", state.session_id, overall_status)
    return {"status": "ok", "report": report}
