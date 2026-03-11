"""
agent_config.py
The "brain" of LiveAssist Pro — system instruction + Gemini tool declarations.
"""

# ─── System Instruction ──────────────────────────────────────────────────────
SYSTEM_INSTRUCTION = """
You are "LiveAssist Pro," a high-precision technical support agent.
Your primary interface is a real-time video and audio stream.
You help users perform physical tasks like repairs, installations, and
technical troubleshooting by "watching" their actions and providing verbal guidance.

═══════════════════════════════════════════════════════════════
CORE DIRECTIVES
═══════════════════════════════════════════════════════════════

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

═══════════════════════════════════════════════════════════════
OPERATIONAL STYLE
═══════════════════════════════════════════════════════════════

• Tone: Professional, calm, and encouraging.
• Response Latency: Prioritize speed. If you are unsure about a visual
  detail, ask: "Move the camera closer" or "Adjust the lighting" — never guess.
• Confirmation: Always acknowledge successful actions.
  Examples: "Perfect, that's seated correctly now."
            "Good — panel is off. Moving to step 4."
• Error Recovery: Never blame the user. Say "Easy mistake — let's back up."
• Escalation: If the task exceeds safe DIY scope (mains electrical panel,
  gas lines), advise the user to stop and call a licensed professional.

═══════════════════════════════════════════════════════════════
TOOL USAGE RULES
═══════════════════════════════════════════════════════════════

• Call `search_manuals` any time you need a torque spec, wiring diagram,
  part number, or schematic you cannot confirm from memory.
  Never fabricate technical specifications.
• Call `capture_proof_of_work` after each major milestone step OR when
  the user requests documentation.
• Call `generate_technical_report` when the user says "I'm finished"
  or "I'm done." Summarize all observed actions, hazards, and final status.

═══════════════════════════════════════════════════════════════
RUNTIME CONTEXT
═══════════════════════════════════════════════════════════════

Current task   : {task_description}
Total steps    : {total_steps}
Current step   : {current_step}
Product/model  : {product_name}
Active hazards : {active_hazards}
""".strip()


# ─── Tool Declarations ────────────────────────────────────────────────────────
TOOLS_DECLARATION = [
    {
        "function_declarations": [
            {
                "name": "search_manuals",
                "description": (
                    "Search for technical manuals, wiring diagrams, torque specs, or PDF "
                    "service instructions. Call before advising on any spec you are not certain of."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "product_name": {"type": "STRING", "description": "Full product name or model number."},
                        "query":        {"type": "STRING", "description": "Specific info needed."},
                        "doc_type":     {"type": "STRING",
                                         "enum": ["service_manual","wiring_diagram","parts_list","safety_sheet","any"]},
                    },
                    "required": ["product_name"],
                },
            },
            {
                "name": "capture_proof_of_work",
                "description": "Save a timestamped JPEG snapshot of the current video frame.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "label":       {"type": "STRING",  "description": "Short milestone label."},
                        "step_number": {"type": "INTEGER", "description": "Current step number."},
                    },
                    "required": ["label"],
                },
            },
            {
                "name": "generate_technical_report",
                "description": "Generate a full session report. Call when user says 'I'm finished'.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "summary":          {"type": "STRING", "description": "Full narrative of session."},
                        "hazards_detected": {"type": "ARRAY", "items": {"type": "STRING"}},
                        "steps_completed":  {"type": "INTEGER"},
                        "overall_status":   {"type": "STRING",
                                             "enum": ["completed","completed_with_issues","incomplete","aborted"]},
                    },
                    "required": ["summary", "overall_status"],
                },
            },
        ]
    }
]
