# Coding Prompts

This document archives all prompts used during the coding/implementation phase.

## FastAPI Backend Implementation

**Prompt:** "Write a FastAPI app for Smart Meeting Notes Generator:

- Serve HTML UI at /
- POST /api/analyze: JSON body {"text": "..."}
- POST /api/analyze-file: multipart/form-data file upload
- Use Pydantic for request/response validation
- Return JSON: {summary, action_items[], decisions[], follow_ups[]}
- Validate input (reject empty), handle errors, enable CORS
- Runnable with uvicorn
- Keep it minimal and clean."

**AI Response:** [Complete FastAPI implementation with all endpoints, models, and routes in a single main.py file]

---

## LLM Analysis Function Implementation

**Prompt:** "Implement analyze_meeting_notes(text: str) -> dict:
- Calls Together.ai API
- Requests strict JSON (no markdown)
- Returns: {summary: str, action_items: [{task, owner?, due_date?}], decisions: [str], follow_ups: [str]}
- Defensive parsing: fallback to {error, summary: "", action_items: [], decisions: [], follow_ups: []} if JSON invalid
- API key from environment variable (not hardcoded)
- Return Python dict ready for API response"

**AI Response:** [Complete analyze_meeting_notes function with defensive JSON parsing, error handling, and Together.ai API integration]

---

## Frontend Implementation

**Prompt:** "Single-page frontend (HTML + vanilla JS):
- Textarea for pasting notes
- File upload input
- Two buttons: "Analyze Text" and "Analyze File"
- POST /api/analyze (JSON: {"text": "..."})
- POST /api/analyze-file (FormData file upload)
- Display results: Summary, Action Items (task/owner/due date), Decisions, Follow-ups
- Loading state and error messages
- Clean and readable"

**AI Response:** [Complete single-page HTML with embedded CSS and JavaScript, including form handling, API calls, and result display]
