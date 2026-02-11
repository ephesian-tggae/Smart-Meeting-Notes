"""
FastAPI server for Smart Meeting Notes Generator
Analyzes meeting transcripts and extracts structured information
"""

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, Response, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any, Literal
import httpx
import json
import re
import os
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime
import markdown
from io import BytesIO

# Optional PDF support - import only if available
try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    from reportlab.lib.enums import TA_LEFT
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# Load environment variables
load_dotenv()

# Configuration
TOGETHER_AI_API_KEY = os.getenv(
    "TOGETHER_AI_API_KEY", "tgp_v1_pMCB-qUW938Aww7f-PUcrwi_u_qzgxmDBlfSCaCbwrw")
TOGETHER_AI_API_URL = "https://api.together.xyz/v1/chat/completions"
TOGETHER_AI_MODEL = "mistralai/Mixtral-8x7B-Instruct-v0.1"

# Get base directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT_DIR = os.path.join(BASE_DIR, "client")
STATIC_DIR = os.path.join(CLIENT_DIR, "static")

# Create FastAPI app
app = FastAPI(title="Smart Meeting Notes Generator", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# Data Models
class AnalyzeRequest(BaseModel):
    """Request model for text analysis"""
    text: str


class AnalyzeResponse(BaseModel):
    """API response model"""
    status: Literal["success", "error"]
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# LLM Service Functions
async def analyze_meeting_notes(text: str) -> dict:
    """
    Analyze meeting notes and return structured JSON response.

    Args:
        text: Meeting transcript text

    Returns:
        dict with keys: summary, action_items, decisions, follow_ups
        On error, returns dict with error field and empty arrays
    """
    # Simplified prompt for strict JSON output
    prompt = f"""Analyze the following meeting transcript and extract structured information.

Return ONLY a valid JSON object (no markdown, no code blocks, no additional text) with this exact structure:
{{
  "summary": "2-3 sentence overview of the meeting",
  "action_items": [
    {{"task": "task description", "owner": "name if mentioned", "due_date": "date if mentioned"}}
  ],
  "decisions": ["decision 1", "decision 2"],
  "follow_ups": ["follow-up item 1", "follow-up item 2"]
}}

Meeting transcript:
{text}

Return ONLY the JSON object, nothing else."""

    system_prompt = "You are a meeting notes analyzer. You MUST return only valid JSON, no markdown, no code blocks, no explanations."

    # Call Together.ai API
    headers = {
        "Authorization": f"Bearer {TOGETHER_AI_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": TOGETHER_AI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,  # Very low temperature for consistent JSON output
        "max_tokens": 2000,
        # Request strict JSON format
        "response_format": {"type": "json_object"}
    }

    try:
        return await _call_together_ai_async(headers, payload)
    except Exception as e:
        # Return fallback on any error
        return {
            "error": f"Failed to analyze meeting notes: {str(e)}",
            "summary": "",
            "action_items": [],
            "decisions": [],
            "follow_ups": []
        }


async def _call_together_ai_async(headers: dict, payload: dict) -> dict:
    """Internal async helper for calling Together.ai"""
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(TOGETHER_AI_API_URL, headers=headers, json=payload)

            if response.status_code != 200:
                return {
                    "error": f"API returned status {response.status_code}",
                    "summary": "",
                    "action_items": [],
                    "decisions": [],
                    "follow_ups": []
                }

            result = response.json()
            if "choices" not in result or len(result["choices"]) == 0:
                return {
                    "error": "No response from API",
                    "summary": "",
                    "action_items": [],
                    "decisions": [],
                    "follow_ups": []
                }

            content = result["choices"][0]["message"]["content"].strip()

            # Defensive JSON parsing
            return _parse_json_response(content)

    except httpx.TimeoutException:
        return {
            "error": "Request timed out",
            "summary": "",
            "action_items": [],
            "decisions": [],
            "follow_ups": []
        }
    except Exception as e:
        return {
            "error": f"Error calling API: {str(e)}",
            "summary": "",
            "action_items": [],
            "decisions": [],
            "follow_ups": []
        }


def _parse_json_response(content: str) -> dict:
    """
    Defensively parse JSON response with multiple fallback strategies.
    Returns dict with error field if parsing fails.
    """
    # Remove markdown code blocks if present
    content = content.strip()
    if content.startswith("```"):
        lines = content.split("\n")
        start_idx = 1
        if lines[0].startswith("```json") or lines[0].startswith("```"):
            start_idx = 1

        end_idx = len(lines)
        for i in range(start_idx, len(lines)):
            if lines[i].strip().startswith("```"):
                end_idx = i
                break

        content = "\n".join(lines[start_idx:end_idx]).strip()

    # Try direct JSON parse
    try:
        parsed = json.loads(content)
        return _validate_and_normalize_response(parsed)
    except json.JSONDecodeError:
        pass

    # Try to extract JSON object from text
    start_idx = content.find("{")
    if start_idx != -1:
        brace_count = 0
        end_idx = start_idx
        in_string = False
        escape_next = False

        for i in range(start_idx, len(content)):
            char = content[i]

            if escape_next:
                escape_next = False
                continue

            if char == '\\':
                escape_next = True
                continue

            if char == '"' and not escape_next:
                in_string = not in_string
                continue

            if not in_string:
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_idx = i + 1
                        break

        if brace_count == 0 and end_idx > start_idx:
            json_str = content[start_idx:end_idx]
            try:
                parsed = json.loads(json_str)
                return _validate_and_normalize_response(parsed)
            except json.JSONDecodeError:
                pass

    # Try to fix common JSON issues
    try:
        fixed = re.sub(r',\s*}', '}', content)
        fixed = re.sub(r',\s*]', ']', fixed)
        fixed = re.sub(r'//.*?$', '', fixed, flags=re.MULTILINE)
        fixed = re.sub(r'/\*.*?\*/', '', fixed, flags=re.DOTALL)
        parsed = json.loads(fixed)
        return _validate_and_normalize_response(parsed)
    except (json.JSONDecodeError, Exception):
        pass

    # All parsing attempts failed - return error response
    return {
        "error": "Could not parse JSON response from LLM",
        "summary": "",
        "action_items": [],
        "decisions": [],
        "follow_ups": []
    }


def _validate_and_normalize_response(parsed: dict) -> dict:
    """
    Validate and normalize the parsed response to match expected structure.
    Returns normalized dict or error dict if validation fails.
    """
    try:
        result = {
            "summary": "",
            "action_items": [],
            "decisions": [],
            "follow_ups": []
        }

        # Extract summary (string)
        if "summary" in parsed:
            if isinstance(parsed["summary"], str):
                result["summary"] = parsed["summary"]
            elif isinstance(parsed["summary"], dict) and "overall_summary" in parsed["summary"]:
                result["summary"] = str(parsed["summary"]["overall_summary"])
            else:
                result["summary"] = str(parsed["summary"])

        # Extract action_items (array of objects with task, optional owner, optional due_date)
        if "action_items" in parsed and isinstance(parsed["action_items"], list):
            for item in parsed["action_items"]:
                if isinstance(item, dict) and "task" in item:
                    action_item = {"task": str(item["task"])}
                    if "owner" in item and item["owner"]:
                        action_item["owner"] = str(item["owner"])
                    if "due_date" in item and item["due_date"]:
                        action_item["due_date"] = str(item["due_date"])
                    result["action_items"].append(action_item)
                elif isinstance(item, str):
                    result["action_items"].append({"task": item})

        # Extract decisions (array of strings)
        if "decisions" in parsed and isinstance(parsed["decisions"], list):
            for decision in parsed["decisions"]:
                if isinstance(decision, str):
                    result["decisions"].append(decision)
                elif isinstance(decision, dict):
                    if "decision" in decision:
                        result["decisions"].append(str(decision["decision"]))
                    elif "text" in decision:
                        result["decisions"].append(str(decision["text"]))

        # Extract follow_ups (array of strings)
        if "follow_ups" in parsed and isinstance(parsed["follow_ups"], list):
            for followup in parsed["follow_ups"]:
                if isinstance(followup, str):
                    result["follow_ups"].append(followup)
                elif isinstance(followup, dict):
                    if "item" in followup:
                        result["follow_ups"].append(str(followup["item"]))
                    elif "text" in followup:
                        result["follow_ups"].append(str(followup["text"]))

        return result

    except Exception as e:
        return {
            "error": f"Error validating response structure: {str(e)}",
            "summary": "",
            "action_items": [],
            "decisions": [],
            "follow_ups": []
        }


# Routes
@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    """Serve the main HTML UI"""
    html_path = os.path.join(CLIENT_DIR, "index.html")
    if os.path.exists(html_path):
        with open(html_path, "r") as f:
            return f.read()
    return HTMLResponse(content="<h1>Smart Meeting Notes Generator</h1><p>HTML file not found</p>")


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_text(request: AnalyzeRequest):
    """Analyze meeting text from JSON request"""
    # Validate input
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    if len(request.text.strip()) < 10:
        raise HTTPException(
            status_code=400, detail="Text must be at least 10 characters")

    try:
        # Analyze the transcript
        result = await analyze_meeting_notes(request.text.strip())
        return AnalyzeResponse(
            status="success",
            data=result
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error processing transcript: {str(e)}")


@app.post("/api/analyze-file", response_model=AnalyzeResponse)
async def analyze_file(file: UploadFile = File(...)):
    """Analyze meeting transcript from uploaded file"""
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    # Check file extension
    allowed_extensions = {'.txt', '.md', '.docx'}
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"File type not supported. Allowed: {', '.join(allowed_extensions)}"
        )

    try:
        # Read file content
        content = await file.read()
        text = content.decode('utf-8')

        # Validate content
        if not text or not text.strip():
            raise HTTPException(
                status_code=400, detail="File is empty or cannot be read")

        if len(text.strip()) < 10:
            raise HTTPException(
                status_code=400, detail="File content must be at least 10 characters")

        # Analyze the transcript
        result = await analyze_meeting_notes(text.strip())
        return AnalyzeResponse(
            status="success",
            data=result
        )
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400, detail="File must be a text file (UTF-8 encoded)")
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error processing file: {str(e)}")


# Export Functions
def generate_markdown(data: Dict[str, Any]) -> str:
    """Generate Markdown format from meeting notes data"""
    md = f"# Meeting Notes\n\n"
    md += f"*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n\n"

    # Summary
    if data.get("summary"):
        md += f"## Summary\n\n{data['summary']}\n\n"

    # Action Items
    if data.get("action_items") and len(data["action_items"]) > 0:
        md += "## Action Items\n\n"
        for item in data["action_items"]:
            md += f"- **{item.get('task', 'Untitled task')}**"
            if item.get("owner"):
                md += f" *(Owner: {item['owner']})*"
            if item.get("due_date"):
                md += f" *(Due: {item['due_date']})*"
            md += "\n"
        md += "\n"

    # Decisions
    if data.get("decisions") and len(data["decisions"]) > 0:
        md += "## Decisions\n\n"
        for decision in data["decisions"]:
            md += f"- {decision}\n"
        md += "\n"

    # Follow-ups
    if data.get("follow_ups") and len(data["follow_ups"]) > 0:
        md += "## Follow-ups\n\n"
        for followup in data["follow_ups"]:
            md += f"- {followup}\n"
        md += "\n"

    return md


def generate_pdf(data: Dict[str, Any]) -> bytes:
    """Generate PDF format from meeting notes data using reportlab"""
    if not PDF_AVAILABLE:
        raise Exception(
            "reportlab is not installed. Please install it with: pip install reportlab")

    try:
        # Create a BytesIO buffer to hold the PDF
        pdf_buffer = BytesIO()
        
        # Create the PDF document
        doc = SimpleDocTemplate(
            pdf_buffer,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18
        )
        
        # Container for the 'Flowable' objects
        story = []
        
        # Define styles
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor='#2563EB',
            spaceAfter=30,
            alignment=TA_LEFT
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            textColor='#374151',
            spaceAfter=12,
            spaceBefore=20,
            alignment=TA_LEFT
        )
        
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontSize=11,
            leading=14,
            spaceAfter=12,
            alignment=TA_LEFT
        )
        
        # Title
        story.append(Paragraph("Meeting Notes", title_style))
        story.append(Paragraph(
            f"<i>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>",
            styles['Normal']
        ))
        story.append(Spacer(1, 0.3*inch))
        
        # Summary section
        if data.get("summary") and data["summary"].strip():
            story.append(Paragraph("Summary", heading_style))
            story.append(Paragraph(_escape_html(data["summary"]), normal_style))
            story.append(Spacer(1, 0.2*inch))
        
        # Action Items section
        if data.get("action_items") and len(data["action_items"]) > 0:
            story.append(Paragraph("Action Items", heading_style))
            for item in data["action_items"]:
                task = item.get('task', 'Untitled task')
                owner = item.get('owner', '')
                due_date = item.get('due_date', '')
                
                item_text = f"<b>{_escape_html(task)}</b>"
                if owner:
                    item_text += f" <i>(Owner: {_escape_html(owner)})</i>"
                if due_date:
                    item_text += f" <i>(Due: {_escape_html(due_date)})</i>"
                
                story.append(Paragraph(item_text, normal_style))
                story.append(Spacer(1, 0.1*inch))
            story.append(Spacer(1, 0.1*inch))
        
        # Decisions section
        if data.get("decisions") and len(data["decisions"]) > 0:
            story.append(Paragraph("Decisions", heading_style))
            for decision in data["decisions"]:
                story.append(Paragraph(f"• {_escape_html(decision)}", normal_style))
                story.append(Spacer(1, 0.1*inch))
            story.append(Spacer(1, 0.1*inch))
        
        # Follow-ups section
        if data.get("follow_ups") and len(data["follow_ups"]) > 0:
            story.append(Paragraph("Follow-ups", heading_style))
            for followup in data["follow_ups"]:
                story.append(Paragraph(f"• {_escape_html(followup)}", normal_style))
                story.append(Spacer(1, 0.1*inch))
        
        # Build PDF
        doc.build(story)
        pdf_buffer.seek(0)
        return pdf_buffer.getvalue()
        
    except ImportError:
        raise Exception(
            "reportlab is not installed. Please install it with: pip install reportlab")
    except Exception as e:
        raise Exception(f"PDF generation failed: {str(e)}")


def _escape_html(text: str) -> str:
    """Escape HTML special characters for safe PDF rendering"""
    if not text:
        return ""
    return (str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#x27;"))


# Export Endpoints
@app.post("/api/export/markdown")
async def export_markdown(request: AnalyzeResponse):
    """Export meeting notes as Markdown"""
    if request.status != "success" or not request.data:
        raise HTTPException(status_code=400, detail="No data to export")

    md_content = generate_markdown(request.data)

    return Response(
        content=md_content,
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="meeting-notes-{datetime.now().strftime("%Y%m%d-%H%M%S")}.md"'
        }
    )


@app.post("/api/export/json")
async def export_json(request: AnalyzeResponse):
    """Export meeting notes as JSON"""
    if request.status != "success" or not request.data:
        raise HTTPException(status_code=400, detail="No data to export")

    json_content = json.dumps(request.data, indent=2, ensure_ascii=False)

    return Response(
        content=json_content,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="meeting-notes-{datetime.now().strftime("%Y%m%d-%H%M%S")}.json"'
        }
    )


@app.post("/api/export/pdf")
async def export_pdf(request: AnalyzeResponse):
    """Export meeting notes as PDF"""
    if request.status != "success" or not request.data:
        raise HTTPException(status_code=400, detail="No data to export")

    try:
        pdf_bytes = generate_pdf(request.data)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="meeting-notes-{datetime.now().strftime("%Y%m%d-%H%M%S")}.pdf"'
            }
        )
    except Exception as e:
        error_msg = str(e)
        # Provide helpful error message
        if "reportlab" in error_msg.lower() or not PDF_AVAILABLE:
            error_msg = "PDF export requires reportlab. Install it with: pip install reportlab"
        elif "PDF generation failed" in error_msg:
            # Extract the actual error from the nested exception
            error_msg = error_msg.replace("PDF generation failed: ", "")
        raise HTTPException(
            status_code=500, detail=error_msg)


if __name__ == "__main__":
    import uvicorn
    print("=" * 50)
    print("Starting Smart Meeting Notes Generator...")
    print("=" * 50)
    print("Server will be available at: http://localhost:8004")
    print("API docs available at: http://localhost:8004/docs")
    print("=" * 50)
    print("Press CTRL+C to stop the server")
    print("=" * 50)
    uvicorn.run(app, host="0.0.0.0", port=8004, log_level="info")
