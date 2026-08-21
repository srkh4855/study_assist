# Study Assistant (Grounded in Your Docs Only)

An intelligent full-stack AI Study Assistant powered by **Google Gemini API**, designed to parse, chunk, and strictly ground study materials (PDF, DOCX, PPTX, TXT) with **zero external hallucinations**.

---

## Features

- **Document Ingestion & Multi-Format Parsing**:
  - Drag-and-drop support for `.pdf`, `.docx`, `.pptx`, `.txt`, `.md`.
  - Automatic semantic text chunking with chunk count indicators (e.g. `6 chunks`).
  - Document selection toggles for selective scoping.
- **Ask Your Documents (`/api/ask`)**:
  - Grounded question-answering strictly constrained to uploaded document chunks.
  - Generates verifiable citation pill badges with chunk ID and source document name.
- **Interactive Quiz Generator (`/api/quiz`)**:
  - Configurable question counts (3, 5, 10, 15, 20 questions).
  - Styles: Mixed, Multiple Choice (4 choices), True/False, Short Answer.
  - Interactive test runner with instant answer validation (correct/incorrect color coding), live score tallying, and grounded explanation drawers.
- **Document Summarizer (`/api/summary`)**:
  - Multi-mode summarization: *Concise*, *Detailed*, *Key Takeaways*, and *Bullet Points*.
  - Clean Markdown formatting with one-click copy to clipboard.
- **In-App Gemini Key Management**:
  - Set `GEMINI_API_KEY` via `.env` file or dynamically through the top-right header settings modal in the UI.

---

## Quick Start

### 1. Launch the Server
Double click `run.bat` or run:
```bash
python run.py
```

### 2. Open in Browser
Visit **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

### 3. Provide your Gemini API Key
- If not already in `.env`, click the **Set API Key** button in the top-right of the interface.
- Paste your Google Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey) and click **Save Key**.

---

## Project Structure

```
study-assistant/
├── backend/
│   ├── app.py                # FastAPI main application & API routes
│   ├── config.py             # Settings, chunking config & API key management
│   ├── document_parser.py    # Multi-format parser (PDF, DOCX, PPTX, TXT)
│   ├── gemini_service.py     # Gemini client (Grounded Ask, Quiz, Summaries)
│   └── requirements.txt      # Python dependencies
├── frontend/
│   ├── index.html            # Main UI matching screenshot layouts
│   ├── styles.css            # Dark theme, serif headings, ochre button styling
│   └── app.js                # Frontend client logic & quiz engine
├── sample_docs/
│   └── Artificial Intelligence.docx # Preloaded sample document (6 chunks)
├── run.py                    # Server launcher
├── run.bat                   # Windows one-click runner
└── README.md
```
