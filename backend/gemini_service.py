import json
import os
import re
import urllib.request
import urllib.error
from typing import List, Dict, Any, Optional
import httpx
from .config import config

class GeminiService:
    def __init__(self):
        self._cached_working_model: Optional[str] = None
        self._discovered_models: List[str] = []

    def get_api_key(self) -> str:
        api_key = config.get_api_key()
        if not api_key:
            raise ValueError("Gemini API key is not configured. Please click 'Set API Key' in the header to enter your key.")
        return api_key.strip()

    def discover_models_via_rest(self, api_key: str) -> List[str]:
        """
        Queries the Gemini REST endpoint to discover all active models for this key.
        """
        urls = [
            f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}",
            f"https://generativelanguage.googleapis.com/v1/models?key={api_key}"
        ]

        found_models = []
        for url in urls:
            try:
                with urllib.request.urlopen(url, timeout=6) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    models_list = data.get("models", [])
                    for m in models_list:
                        name = m.get("name", "").replace("models/", "")
                        methods = m.get("supportedGenerationMethods", []) or m.get("supportedActions", [])
                        if not methods or "generateContent" in methods:
                            if name and name not in found_models:
                                found_models.append(name)
                if found_models:
                    break
            except Exception as e:
                continue

        return found_models

    def _get_models_to_try(self) -> List[str]:
        api_key = self.get_api_key()

        # If we already found a working model, put it first
        candidates = []
        if self._cached_working_model:
            candidates.append(self._cached_working_model)

        # Priority list of known current Gemini models
        priority_models = [
            "gemini-2.0-flash",
            "gemini-2.0-flash-exp",
            "gemini-1.5-flash",
            "gemini-1.5-flash-latest",
            "gemini-1.5-flash-001",
            "gemini-1.5-flash-002",
            "gemini-2.5-flash",
            "gemini-1.5-pro",
            "gemini-1.5-pro-latest",
            "gemini-pro"
        ]

        for p in priority_models:
            if p not in candidates:
                candidates.append(p)

        # Try dynamic discovery via API
        if not self._discovered_models:
            discovered = self.discover_models_via_rest(api_key)
            if discovered:
                self._discovered_models = discovered
                # Prepend discovered models to candidates
                for d in discovered:
                    if d not in candidates:
                        candidates.append(d)

        return candidates

    def _call_gemini_rest(self, model_name: str, prompt: str, system_instruction: Optional[str] = None) -> str:
        api_key = self.get_api_key()

        # Try v1beta and v1
        api_versions = ["v1beta", "v1"]
        last_error = None

        for version in api_versions:
            url = f"https://generativelanguage.googleapis.com/{version}/models/{model_name}:generateContent?key={api_key}"

            payload = {
                "contents": [
                    {
                        "parts": [{"text": prompt}]
                    }
                ],
                "generationConfig": {
                    "temperature": 0.2,
                    "topP": 0.95
                }
            }

            if system_instruction:
                payload["systemInstruction"] = {
                    "parts": [{"text": system_instruction}]
                }

            headers = {"Content-Type": "application/json"}
            json_data = json.dumps(payload).encode("utf-8")

            req = urllib.request.Request(url, data=json_data, headers=headers, method="POST")

            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    res_body = json.loads(resp.read().decode("utf-8"))
                    candidates = res_body.get("candidates", [])
                    if candidates:
                        content = candidates[0].get("content", {})
                        parts = content.get("parts", [])
                        if parts:
                            return parts[0].get("text", "")
            except urllib.error.HTTPError as he:
                err_text = he.read().decode("utf-8", errors="ignore")
                last_error = f"HTTP {he.code}: {err_text}"
            except Exception as e:
                last_error = str(e)

        raise RuntimeError(last_error or f"Failed on model {model_name}")

    def generate_text(self, prompt: str, system_instruction: Optional[str] = None) -> str:
        models = self._get_models_to_try()
        last_err = None

        for model in models:
            try:
                text = self._call_gemini_rest(model, prompt, system_instruction)
                if text:
                    self._cached_working_model = model
                    config.DEFAULT_MODEL = model
                    return text
            except Exception as e:
                last_err = e
                continue

        # If all candidate models failed, give clear diagnostic
        key = config.get_api_key()
        hint = ""
        if key and not key.startswith("AIzaSy"):
            hint = "\n\nNote: Your API key does not start with 'AIzaSy'. Standard Gemini API keys from Google AI Studio begin with 'AIzaSy...'. If you used an access token or OAuth token, please generate an API key at https://aistudio.google.com/app/apikey"

        raise RuntimeError(f"Gemini API request failed on all tested models. Last error: {str(last_err)}{hint}")

    def ask(self, question: str, chunks: List[Dict[str, Any]], scoped_docs: List[str]) -> Dict[str, Any]:
        if not chunks:
            return {
                "answer": "No document content is available to answer your question. Please upload and select documents first.",
                "citations": [],
                "grounded": False
            }

        context_parts = []
        for i, c in enumerate(chunks):
            doc_name = c.get("doc_name", "Document")
            chunk_id = c.get("chunk_id", i + 1)
            text = c.get("text", "")
            page_info = f", Page/Slide: {c.get('page_or_slide')}" if c.get('page_or_slide') else ""
            context_parts.append(f"--- [EXCERPT #{chunk_id}] (Source: {doc_name}{page_info}) ---\n{text}")

        context_str = "\n\n".join(context_parts)

        system_prompt = (
            "You are a strict, intelligent Study Assistant grounded ONLY in the user's uploaded documents.\n"
            "CRITICAL RULES:\n"
            "1. Answer the user's question using ONLY the provided excerpts below. Do NOT use outside knowledge.\n"
            "2. Do NOT extrapolate, speculate, or fabricate information.\n"
            "3. If the answer cannot be found in the provided excerpts, explicitly say: "
            "\"The provided documents do not contain information to answer this question.\"\n"
            "4. For every claim, fact, or definition you state, cite the source excerpt like [Source: DocumentName, Chunk #].\n"
            "5. Format the answer cleanly using Markdown (bolding, bullet points, headers if helpful).\n"
        )

        user_prompt = f"""
STUDY DOCUMENTS CONTEXT:
{context_str}

USER QUESTION:
{question}

Provide a direct, accurate, grounded response:
"""

        raw_response = self.generate_text(user_prompt, system_instruction=system_prompt)

        citations = []
        for c in chunks:
            chunk_marker = f"Chunk #{c.get('chunk_id')}"
            chunk_marker_short = f"#{c.get('chunk_id')}"
            doc_name = c.get("doc_name", "")
            if chunk_marker in raw_response or chunk_marker_short in raw_response or (doc_name and doc_name in raw_response):
                citations.append({
                    "chunk_id": c.get("chunk_id"),
                    "doc_name": doc_name,
                    "preview": c.get("text", "")[:120] + "..." if len(c.get("text", "")) > 120 else c.get("text", ""),
                    "page_or_slide": c.get("page_or_slide")
                })

        return {
            "answer": raw_response,
            "citations": citations,
            "grounded": "do not contain information" not in raw_response.lower()
        }

    def generate_quiz(self, chunks: List[Dict[str, Any]], num_questions: int = 5, question_type: str = "Mixed", scoped_docs: List[str] = None) -> Dict[str, Any]:
        if not chunks:
            return {"error": "No documents selected. Please select at least one document to generate a quiz.", "questions": []}

        context_parts = []
        for i, c in enumerate(chunks):
            doc_name = c.get("doc_name", "Document")
            chunk_id = c.get("chunk_id", i + 1)
            text = c.get("text", "")
            context_parts.append(f"[{doc_name} - Chunk {chunk_id}]:\n{text}")

        context_str = "\n\n".join(context_parts)

        type_instructions = {
            "Mixed": "Create a blend of Multiple Choice (4 options A-D), True/False (2 options True/False), and Short Concept questions.",
            "Multiple Choice": "All questions must be 4-choice Multiple Choice (A, B, C, D) with exactly one correct answer.",
            "True / False": "All questions must be True or False statements.",
            "Short Answer": "Questions should test key definitions and concepts with concise model answers."
        }.get(question_type, "Create a blend of Multiple Choice and True/False questions.")

        system_prompt = (
            "You are an expert educational quiz creator. You generate structured quizzes based strictly on provided document excerpts.\n"
            "You MUST output valid JSON ONLY, strictly conforming to the requested schema. No conversational filler or markdown fences outside JSON."
        )

        user_prompt = f"""
DOCUMENT CONTENT:
{context_str}

TASK:
Generate a {num_questions}-question quiz.
Question Style: {type_instructions}

Return a valid JSON object matching EXACTLY this JSON structure:
{{
  "title": "Quiz on Selected Material",
  "num_questions": {num_questions},
  "questions": [
    {{
      "id": 1,
      "type": "multiple_choice",
      "question": "Clear question text based on the document?",
      "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"],
      "correct_answer": "A",
      "explanation": "Concise explanation of why this answer is correct according to the notes.",
      "source_doc": "Document Name"
    }}
  ]
}}
"""

        raw_response = self.generate_text(user_prompt, system_instruction=system_prompt)
        
        cleaned_json = raw_response.strip()
        if "```json" in cleaned_json:
            match = re.search(r'```json\s*(.*?)\s*```', cleaned_json, re.DOTALL)
            if match:
                cleaned_json = match.group(1)
        elif "```" in cleaned_json:
            match = re.search(r'```\s*(.*?)\s*```', cleaned_json, re.DOTALL)
            if match:
                cleaned_json = match.group(1)

        try:
            quiz_data = json.loads(cleaned_json)
            return quiz_data
        except Exception as e:
            return {
                "title": "Generated Quiz",
                "raw_text": raw_response,
                "error": f"Failed to parse structured JSON: {str(e)}",
                "questions": []
            }

    def generate_summary(self, chunks: List[Dict[str, Any]], summary_type: str = "Concise", scoped_docs: List[str] = None) -> Dict[str, Any]:
        if not chunks:
            return {"error": "No documents selected. Please select at least one document to summarize.", "summary": ""}

        context_parts = []
        for i, c in enumerate(chunks):
            doc_name = c.get("doc_name", "Document")
            chunk_id = c.get("chunk_id", i + 1)
            text = c.get("text", "")
            context_parts.append(f"[{doc_name} - Part {chunk_id}]:\n{text}")

        context_str = "\n\n".join(context_parts)

        style_prompts = {
            "Concise": "Provide a high-density, concise executive summary (2-3 paragraphs max) capturing the core essence without fluff.",
            "Detailed": "Provide a comprehensive, in-depth breakdown covering all major topics, subtopics, methodologies, and findings with clear sections.",
            "Key Takeaways": "Provide a structured list of the most critical key takeaways, core definitions, and primary findings with bold headlines.",
            "Bullet Points": "Provide clean, digestible bullet points organized by topic or concept."
        }

        chosen_style = style_prompts.get(summary_type, style_prompts["Concise"])

        system_prompt = (
            "You are an expert study summarizer. You synthesize document content strictly from what is provided.\n"
            "Organize your summary with clean Markdown headings, bullet points, and key highlights."
        )

        user_prompt = f"""
DOCUMENTS TO SUMMARIZE:
{context_str}

SUMMARY INSTRUCTION:
Style: {summary_type}
Guideline: {chosen_style}

Generate a clear, beautifully formatted Markdown summary:
"""

        summary_text = self.generate_text(user_prompt, system_instruction=system_prompt)
        
        return {
            "summary": summary_text,
            "summary_type": summary_type,
            "documents": scoped_docs or []
        }

gemini_service = GeminiService()
