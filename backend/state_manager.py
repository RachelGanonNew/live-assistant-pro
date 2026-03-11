"""
state_manager.py  —  Per-session task state for LiveAssist Pro.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class SessionStateManager:
    session_id: str

    # Task context
    task_description: str = "General technical assistance"
    product_name: str     = "Unknown product"
    total_steps: int      = 0
    current_step: int     = 0

    # Safety
    active_hazards: list  = field(default_factory=list)
    alert_count: int      = 0
    power_isolated: bool  = False

    # Documentation
    captures: list        = field(default_factory=list)

    # Frame pipeline
    last_frame_b64: Optional[str] = None
    last_frame_sent_ts: float     = 0.0
    frame_count: int              = 0

    # Session report (populated when generate_technical_report is called)
    report: Optional[dict] = None

    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    # ── Helpers ───────────────────────────────────────────────────────────────
    def add_hazard(self, h: str):
        if h not in self.active_hazards:
            self.active_hazards.append(h)

    def resolve_hazard(self, h: str):
        self.active_hazards = [x for x in self.active_hazards if x != h]

    def advance_step(self) -> int:
        if self.total_steps == 0 or self.current_step < self.total_steps:
            self.current_step += 1
        return self.current_step

    def add_capture(self, filename: str, label: str):
        self.captures.append({
            "filename": filename, "label": label,
            "step": self.current_step, "ts": datetime.utcnow().isoformat(),
        })

    def to_dict(self) -> dict:
        return {
            "session_id":      self.session_id,
            "task_description": self.task_description,
            "product_name":    self.product_name,
            "current_step":    self.current_step,
            "total_steps":     self.total_steps,
            "progress_pct":    round(self.current_step / self.total_steps * 100)
                               if self.total_steps else 0,
            "active_hazards":  self.active_hazards,
            "alert_count":     self.alert_count,
            "power_isolated":  self.power_isolated,
            "captures_count":  len(self.captures),
            "captures":        self.captures,
            "frame_count":     self.frame_count,
            "report":          self.report,
            "started_at":      self.started_at,
        }

    def format_system_context(self, template: str) -> str:
        return template.format(
            task_description=self.task_description,
            total_steps=self.total_steps or "unknown",
            current_step=self.current_step,
            product_name=self.product_name,
            active_hazards=", ".join(self.active_hazards) if self.active_hazards else "none",
        )
