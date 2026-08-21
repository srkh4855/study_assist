import os
import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel

from .config import config, BACKEND_DIR, PROJECT_ROOT, UPLOAD_DIR
from .document_parser import DocumentParser
from .gemini_service import gemini_service

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Preload sample doc if available
    sample_doc = PROJECT_ROOT / "sample_docs" / "Artificial Intelligence.docx"
    if sample_doc.exists() and not DOCUMENTS_STORE:
        try:
            doc_data = DocumentParser.process_file(sample_doc, "Artificial Intelligence.docx")
            DOCUMENTS_STORE[doc_data["id"]] = doc_data
            print(f"[Study Assistant] Preloaded sample document: {doc_data['filename']} with {doc_data['num_chunks']} chunks.")
        except Exception as e:
            print(f"[Study Assistant] Error loading sample document: {e}")
    yield

app = FastAPI(
    title="Study Assistant API",
    description="Backend API for Document Grounded Study Assistant with Gemini AI",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory document store
DOCUMENTS_STORE = {}

class ApiKeyPayload(BaseModel):
    api_key: str

class AskPayload(BaseModel):
    question: str
    document_ids: Optional[List[str]] = []

class QuizPayload(BaseModel):
    document_ids: Optional[List[str]] = []
    num_questions: int = 5
    question_type: str = "Mixed"

class SummaryPayload(BaseModel):
    document_ids: Optional[List[str]] = []
    summary_type: str = "Concise"

@app.get("/api/status")
def get_status():
    api_key = config.get_api_key()
    has_key = bool(api_key and len(api_key.strip()) > 5)
    masked_key = f"{api_key[:4]}...{api_key[-4:]}" if has_key else ""
    return {
        "status": "online",
        "has_api_key": has_key,
        "masked_key": masked_key,
        "default_model": config.DEFAULT_MODEL,
        "total_documents": len(DOCUMENTS_STORE),
        "total_chunks": sum(d["num_chunks"] for d in DOCUMENTS_STORE.values())
    }

@app.post("/api/set-api-key")
def set_api_key(payload: ApiKeyPayload):
    key = payload.api_key.strip()
    if not key:
        raise HTTPException(status_code=400, detail="API Key cannot be empty")
    config.set_api_key(key)
    return {"message": "API key updated successfully", "has_api_key": True}

@app.get("/api/documents")
def list_documents():
    docs = []
    for doc_id, doc in DOCUMENTS_STORE.items():
        docs.append({
            "id": doc["id"],
            "filename": doc["filename"],
            "file_type": doc["file_type"],
            "num_chunks": doc["num_chunks"],
            "char_count": doc.get("char_count", 0)
        })
    return {"documents": docs}

@app.post("/api/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")
    
    uploaded_docs = []
    for file in files:
        safe_filename = Path(file.filename).name
        dest_path = UPLOAD_DIR / safe_filename

        # Write uploaded file to disk
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Parse and chunk
        try:
            doc_data = DocumentParser.process_file(dest_path, safe_filename)
            DOCUMENTS_STORE[doc_data["id"]] = doc_data
            uploaded_docs.append({
                "id": doc_data["id"],
                "filename": doc_data["filename"],
                "file_type": doc_data["file_type"],
                "num_chunks": doc_data["num_chunks"]
            })
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to process {safe_filename}: {str(e)}")

    return {
        "message": f"Successfully processed {len(uploaded_docs)} document(s).",
        "documents": uploaded_docs
    }

@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str):
    if doc_id not in DOCUMENTS_STORE:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc = DOCUMENTS_STORE.pop(doc_id)
    return {"message": f"Deleted {doc['filename']}.", "id": doc_id}

def _get_target_chunks(document_ids: Optional[List[str]]) -> tuple[List[dict], List[str]]:
    """Helper to collect chunks and filenames for selected doc IDs or all docs."""
    chunks = []
    doc_names = []
    
    if document_ids and len(document_ids) > 0:
        target_docs = [DOCUMENTS_STORE[d_id] for d_id in document_ids if d_id in DOCUMENTS_STORE]
    else:
        target_docs = list(DOCUMENTS_STORE.values())

    for doc in target_docs:
        doc_names.append(doc["filename"])
        chunks.extend(doc["chunks"])

    return chunks, doc_names

@app.post("/api/ask")
def ask_question(payload: AskPayload):
    if not DOCUMENTS_STORE:
        raise HTTPException(status_code=400, detail="Please upload at least one document first.")
    
    chunks, doc_names = _get_target_chunks(payload.document_ids)
    
    if not chunks:
        raise HTTPException(status_code=400, detail="No chunks found in selected documents.")

    try:
        result = gemini_service.ask(
            question=payload.question,
            chunks=chunks,
            scoped_docs=doc_names
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/quiz")
def generate_quiz(payload: QuizPayload):
    if not DOCUMENTS_STORE:
        raise HTTPException(status_code=400, detail="Please upload at least one document first.")

    # In screenshot: quiz requires at least one document selected in sidebar
    if not payload.document_ids or len(payload.document_ids) == 0:
        # Fallback to all if none explicitly selected, or prompt user
        chunks, doc_names = _get_target_chunks([])
    else:
        chunks, doc_names = _get_target_chunks(payload.document_ids)

    if not chunks:
        raise HTTPException(status_code=400, detail="No document content found to generate quiz.")

    try:
        quiz_data = gemini_service.generate_quiz(
            chunks=chunks,
            num_questions=payload.num_questions,
            question_type=payload.question_type,
            scoped_docs=doc_names
        )
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/summary")
def generate_summary(payload: SummaryPayload):
    if not DOCUMENTS_STORE:
        raise HTTPException(status_code=400, detail="Please upload at least one document first.")

    if not payload.document_ids or len(payload.document_ids) == 0:
        chunks, doc_names = _get_target_chunks([])
    else:
        chunks, doc_names = _get_target_chunks(payload.document_ids)

    if not chunks:
        raise HTTPException(status_code=400, detail="No document content found to generate summary.")

    try:
        summary_result = gemini_service.generate_summary(
            chunks=chunks,
            summary_type=payload.summary_type,
            scoped_docs=doc_names
        )
        return summary_result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Mount Frontend static files
FRONTEND_DIR = PROJECT_ROOT / "frontend"
FRONTEND_DIR.mkdir(exist_ok=True, parents=True)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Frontend not found"}
