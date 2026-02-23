# Smart Meeting Notes Generator

A FastAPI web application that analyzes meeting transcripts and extracts structured information including summaries, action items, decisions, and follow-ups.

## Features

- Upload meeting transcript files (.txt, .md, .docx)
- Paste meeting notes directly
- AI-powered extraction of:
  - Meeting summary
  - Action items with owners and deadlines
  - Decisions with context and rationale
  - Follow-up items
- **Export functionality:**
  - Export to Markdown (.md) - formatted meeting notes
  - Export to JSON (.json) - structured data for integrations
  - Export to PDF (.pdf) - shareable document format
  - Copy to clipboard - quick sharing
- **Modern, interactive web interface:**
  - Animated background with floating particles
  - Smooth entrance animations and transitions
  - Confetti celebration when results appear
  - Glassmorphism design with gradient backgrounds
  - Responsive design for all devices
- RESTful API endpoints

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables (optional):
   - Copy `.env.example` to `.env` (if it exists) or create a `.env` file in the project root
   - Add your Together.ai API key:
   ```
   TOGETHER_AI_API_KEY=your_api_key_here
   ```

   If not set, the app will use a default key (for development only).

## Running

From the project root directory (`meeting-notes/`), choose one of the following options:

### Option 1: Using run.py (Recommended)
```bash
python run.py
```

### Option 2: Direct Python
```bash
python server/main.py
```

### Option 3: Uvicorn
```bash
uvicorn server.main:app --host 0.0.0.0 --port 8004 --reload
```

The server will start at `http://localhost:8004`

## API Endpoints

### POST /api/analyze
Analyze meeting text from JSON request.

**Request:**
```json
{
  "text": "Meeting transcript text here..."
}
```

**Response:**
```json
{
  "status": "success",
  "data": {
    "summary": "2-3 sentence overview of the meeting",
    "action_items": [
      {"task": "task description", "owner": "name if mentioned", "due_date": "date if mentioned"}
    ],
    "decisions": ["decision 1", "decision 2"],
    "follow_ups": ["follow-up item 1", "follow-up item 2"]
  }
}
```

### POST /api/analyze-file
Analyze meeting transcript from uploaded file.

**Request:** multipart/form-data with `file` field

**Response:** Same as `/api/analyze`

### POST /api/export/markdown
Export meeting notes as Markdown file.

**Request:** JSON body with `AnalyzeResponse` format (from `/api/analyze`)

**Response:** Markdown file download

### POST /api/export/json
Export meeting notes as JSON file.

**Request:** JSON body with `AnalyzeResponse` format (from `/api/analyze`)

**Response:** JSON file download

### POST /api/export/pdf
Export meeting notes as PDF file.

**Request:** JSON body with `AnalyzeResponse` format (from `/api/analyze`)

**Response:** PDF file download

**Note:** PDF export requires `reportlab` to be installed on the server.

## Project Structure

```
meeting-notes/
├── server/
│   └── main.py          # FastAPI app, routes, models, and LLM service (all in one file)
├── client/
│   └── index.html        # Web UI
├── prompts/              # Additional documentation and prompts
├── requirements.txt      # Python dependencies
├── run.py               # Server startup script (recommended)
├── .env.example         # Example environment variables file
└── README.md            # This file
```

## Requirements

- Python 3.8+
- FastAPI
- Together.ai API key (for LLM processing)
- reportlab (for PDF export functionality)

All dependencies are listed in `requirements.txt` and will be installed automatically when you run `pip install -r requirements.txt`.