// Study Assistant Frontend Client

document.addEventListener("DOMContentLoaded", () => {
  // State
  let documents = [];
  let selectedDocIds = new Set();
  let currentTab = "ask";
  let hasApiKey = false;

  // DOM Elements
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("fileInput");
  const uploadLoader = document.getElementById("uploadLoader");
  const docCountEl = document.getElementById("docCount");
  const documentsListEl = document.getElementById("documentsList");
  
  // Tabs
  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabContents = document.querySelectorAll(".tab-content");

  // Ask View
  const askInput = document.getElementById("askInput");
  const askBtn = document.getElementById("askBtn");
  const askFeed = document.getElementById("askFeed");
  const askEmptyState = document.getElementById("askEmptyState");

  // Quiz View
  const quizNumSelect = document.getElementById("quizNumSelect");
  const quizTypeSelect = document.getElementById("quizTypeSelect");
  const generateQuizBtn = document.getElementById("generateQuizBtn");
  const quizContainer = document.getElementById("quizContainer");
  const quizEmptyState = document.getElementById("quizEmptyState");

  // Summary View
  const summaryTypeSelect = document.getElementById("summaryTypeSelect");
  const generateSummaryBtn = document.getElementById("generateSummaryBtn");
  const summaryContainer = document.getElementById("summaryContainer");
  const summaryEmptyState = document.getElementById("summaryEmptyState");

  // API Key Modal
  const apiKeyBtn = document.getElementById("apiKeyBtn");
  const apiKeyModal = document.getElementById("apiKeyModal");
  const closeModalBtn = document.getElementById("closeModalBtn");
  const saveApiKeyBtn = document.getElementById("saveApiKeyBtn");
  const apiKeyInput = document.getElementById("apiKeyInput");
  const apiKeyStatusDot = document.getElementById("apiKeyStatusDot");
  const apiKeyStatusText = document.getElementById("apiKeyStatusText");
  const modalStatusMsg = document.getElementById("modalStatusMsg");

  // ---------------------------------------------------------
  // 1. Initial State & Status Check
  // ---------------------------------------------------------
  async function checkStatus() {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();
      hasApiKey = data.has_api_key;
      
      if (hasApiKey) {
        apiKeyStatusDot.className = "status-dot active";
        apiKeyStatusText.textContent = "Gemini Ready";
      } else {
        apiKeyStatusDot.className = "status-dot missing";
        apiKeyStatusText.textContent = "Set API Key";
      }
    } catch (e) {
      console.warn("Could not fetch server status:", e);
    }
  }

  async function fetchDocuments() {
    try {
      const res = await fetch("/api/documents");
      const data = await res.json();
      documents = data.documents || [];
      renderDocumentsList();
    } catch (e) {
      console.error("Error fetching documents:", e);
    }
  }

  // ---------------------------------------------------------
  // 2. Document List & Selection Rendering
  // ---------------------------------------------------------
  function renderDocumentsList() {
    docCountEl.textContent = documents.length;
    documentsListEl.innerHTML = "";

    if (documents.length === 0) {
      return;
    }

    documents.forEach((doc) => {
      const isSelected = selectedDocIds.has(doc.id);
      const card = document.createElement("div");
      card.className = `doc-card ${isSelected ? "selected" : ""}`;
      card.dataset.id = doc.id;

      card.innerHTML = `
        <div class="doc-info">
          <span class="doc-name">${escapeHtml(doc.filename)}</span>
          <span class="doc-chunks">${doc.num_chunks} chunk${doc.num_chunks !== 1 ? "s" : ""}</span>
        </div>
        <div class="doc-card-actions">
          <span class="doc-badge-type">${doc.file_type}</span>
          <button class="doc-delete-btn" title="Delete document" data-delete-id="${doc.id}">
            &times;
          </button>
        </div>
      `;

      // Card click toggles selection (except when clicking delete)
      card.addEventListener("click", (e) => {
        if (e.target.closest(".doc-delete-btn")) return;
        toggleDocSelection(doc.id);
      });

      // Delete action
      const delBtn = card.querySelector(".doc-delete-btn");
      delBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteDocument(doc.id);
      });

      documentsListEl.appendChild(card);
    });

    updateEmptyStates();
  }

  function toggleDocSelection(docId) {
    if (selectedDocIds.has(docId)) {
      selectedDocIds.delete(docId);
    } else {
      selectedDocIds.add(docId);
    }
    renderDocumentsList();
  }

  async function deleteDocument(docId) {
    try {
      await fetch(`/api/documents/${docId}`, { method: "DELETE" });
      selectedDocIds.delete(docId);
      await fetchDocuments();
    } catch (e) {
      alert("Failed to delete document: " + e.message);
    }
  }

  function updateEmptyStates() {
    // If documents are present, guide user for Quiz & Summary
    const hasSelection = selectedDocIds.size > 0;
    const hasAnyDocs = documents.length > 0;

    if (quizEmptyState) {
      if (!hasAnyDocs) {
        quizEmptyState.innerHTML = `<p>Upload a document first to generate quizzes.</p>`;
      } else if (!hasSelection) {
        quizEmptyState.innerHTML = `<p>Select at least one document in the sidebar to generate a quiz.</p>`;
      }
    }

    if (summaryEmptyState) {
      if (!hasAnyDocs) {
        summaryEmptyState.innerHTML = `<p>Upload a document first to generate summaries.</p>`;
      } else if (!hasSelection) {
        summaryEmptyState.innerHTML = `<p>Select at least one document in the sidebar to summarize.</p>`;
      }
    }
  }

  // ---------------------------------------------------------
  // 3. File Uploads (Drag & Drop + Click)
  // ---------------------------------------------------------
  dropzone.addEventListener("click", () => fileInput.click());

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) {
      handleFilesUpload(e.dataTransfer.files);
    }
  });

  fileInput.addEventListener("change", (e) => {
    if (e.target.files.length > 0) {
      handleFilesUpload(e.target.files);
    }
  });

  async function handleFilesUpload(fileList) {
    const formData = new FormData();
    for (let i = 0; i < fileList.length; i++) {
      formData.append("files", fileList[i]);
    }

    uploadLoader.classList.remove("hidden");
    const dropText = dropzone.querySelector(".dropzone-text");
    if (dropText) dropText.style.display = "none";

    try {
      const res = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || "Upload failed");
      }

      await fetchDocuments();
    } catch (err) {
      alert("Error uploading documents: " + err.message);
    } finally {
      uploadLoader.classList.add("hidden");
      if (dropText) dropText.style.display = "block";
      fileInput.value = "";
    }
  }

  // ---------------------------------------------------------
  // 4. Tab Navigation
  // ---------------------------------------------------------
  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const tabKey = btn.dataset.tab;
      currentTab = tabKey;

      tabBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");

      tabContents.forEach((c) => c.classList.remove("active"));
      document.getElementById(`tab-${tabKey}`).classList.add("active");
    });
  });

  // ---------------------------------------------------------
  // 5. Tab 1: Ask Flow
  // ---------------------------------------------------------
  askBtn.addEventListener("click", handleAsk);
  askInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") handleAsk();
  });

  async function handleAsk() {
    const question = askInput.value.trim();
    if (!question) return;

    if (documents.length === 0) {
      alert("Please upload at least one document first.");
      return;
    }

    if (!hasApiKey) {
      openApiKeyModal();
      return;
    }

    // Hide empty state
    if (askEmptyState) askEmptyState.style.display = "none";

    // Append user card
    const cardId = "qa-" + Date.now();
    const qaCard = document.createElement("div");
    qaCard.className = "qa-card";
    qaCard.id = cardId;
    qaCard.innerHTML = `
      <div class="qa-question-row">
        <span class="qa-q-badge">Question</span>
        <span class="qa-question-text">${escapeHtml(question)}</span>
      </div>
      <div class="qa-answer-body">
        <div class="upload-loader" style="justify-content: flex-start;">
          <div class="spinner"></div>
          <span>Consulting grounded documents...</span>
        </div>
      </div>
    `;
    askFeed.prepend(qaCard);
    askInput.value = "";

    try {
      const docIds = Array.from(selectedDocIds);
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, document_ids: docIds }),
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to get answer");

      const answerHtml = marked.parse(data.answer);
      let citationsHtml = "";
      if (data.citations && data.citations.length > 0) {
        citationsHtml = `
          <div class="qa-citations-row">
            <span class="citation-label">Sources:</span>
            ${data.citations.map(c => `
              <span class="citation-pill" title="${escapeHtml(c.preview)}">
                ${escapeHtml(c.doc_name)} (Chunk #${c.chunk_id}${c.page_or_slide ? `, p.${c.page_or_slide}` : ''})
              </span>
            `).join("")}
          </div>
        `;
      }

      qaCard.querySelector(".qa-answer-body").innerHTML = answerHtml + citationsHtml;
    } catch (err) {
      qaCard.querySelector(".qa-answer-body").innerHTML = `
        <p style="color: var(--error-color);">Error: ${escapeHtml(err.message)}</p>
      `;
    }
  }

  // ---------------------------------------------------------
  // 6. Tab 2: Quiz Flow
  // ---------------------------------------------------------
  generateQuizBtn.addEventListener("click", handleGenerateQuiz);

  async function handleGenerateQuiz() {
    if (documents.length === 0) {
      alert("Please upload at least one document first.");
      return;
    }

    if (!hasApiKey) {
      openApiKeyModal();
      return;
    }

    const numQuestions = parseInt(quizNumSelect.value, 10);
    const questionType = quizTypeSelect.value;
    const docIds = Array.from(selectedDocIds);

    generateQuizBtn.disabled = true;
    generateQuizBtn.textContent = "Building quiz...";

    quizContainer.innerHTML = `
      <div class="empty-state-card">
        <div class="upload-loader">
          <div class="spinner"></div>
          <span>Generating ${numQuestions} ${questionType} questions from notes...</span>
        </div>
      </div>
    `;

    try {
      const res = await fetch("/api/quiz", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_ids: docIds,
          num_questions: numQuestions,
          question_type: questionType,
        }),
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to create quiz");

      renderQuiz(data);
    } catch (err) {
      quizContainer.innerHTML = `
        <div class="empty-state-card">
          <p style="color: var(--error-color);">Failed to generate quiz: ${escapeHtml(err.message)}</p>
        </div>
      `;
    } finally {
      generateQuizBtn.disabled = false;
      generateQuizBtn.textContent = "Generate quiz";
    }
  }

  function renderQuiz(quizData) {
    const questions = quizData.questions || [];
    if (questions.length === 0) {
      quizContainer.innerHTML = `
        <div class="empty-state-card">
          <p>No questions could be generated. Try selecting another document.</p>
        </div>
      `;
      return;
    }

    let score = 0;
    let answeredCount = 0;

    const wrapper = document.createElement("div");
    wrapper.className = "quiz-wrapper";

    // Header Score Bar
    const scoreBar = document.createElement("div");
    scoreBar.className = "quiz-score-header";
    scoreBar.innerHTML = `
      <span class="quiz-score-title">${escapeHtml(quizData.title || "Interactive Practice Quiz")}</span>
      <span class="quiz-score-badge" id="liveScoreBadge">Score: 0 / ${questions.length}</span>
    `;
    wrapper.appendChild(scoreBar);

    questions.forEach((q, idx) => {
      const qCard = document.createElement("div");
      qCard.className = "quiz-card";

      const options = q.options || [];
      const optionsHtml = options.map((opt, optIdx) => {
        // Extract letter like 'A' or use full option
        const letterMatch = opt.match(/^([A-D])[\).\s]/i);
        const optKey = letterMatch ? letterMatch[1].toUpperCase() : opt;
        return `
          <button class="quiz-option-btn" data-key="${escapeHtml(optKey)}" data-full="${escapeHtml(opt)}">
            ${escapeHtml(opt)}
          </button>
        `;
      }).join("");

      qCard.innerHTML = `
        <div class="quiz-q-header">
          <span class="quiz-q-num">Q${idx + 1}.</span>
          <span class="quiz-q-text">${escapeHtml(q.question)}</span>
        </div>
        <div class="quiz-options-list">
          ${optionsHtml}
        </div>
        <div class="quiz-explanation-box hidden">
          <strong>Explanation:</strong> ${escapeHtml(q.explanation || "Grounded in uploaded document material.")}
          ${q.source_doc ? `<br><small style="color: #6C7A8D;">Source: ${escapeHtml(q.source_doc)}</small>` : ""}
        </div>
      `;

      // Add interactive option selection
      const optBtns = qCard.querySelectorAll(".quiz-option-btn");
      const expBox = qCard.querySelector(".quiz-explanation-box");

      optBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
          // Disable all buttons in this question
          optBtns.forEach(b => b.disabled = true);
          answeredCount++;

          const selectedKey = btn.dataset.key;
          const correctKey = (q.correct_answer || "").trim().toUpperCase();

          // Check match
          const isCorrect = (selectedKey === correctKey) || 
                            (btn.dataset.full.trim().toLowerCase().startsWith(correctKey.toLowerCase()));

          if (isCorrect) {
            btn.classList.add("correct");
            score++;
          } else {
            btn.classList.add("incorrect");
            // Highlight correct one
            optBtns.forEach(b => {
              if (b.dataset.key === correctKey || b.dataset.full.trim().toLowerCase().startsWith(correctKey.toLowerCase())) {
                b.classList.add("correct");
              }
            });
          }

          // Show explanation
          expBox.classList.remove("hidden");

          // Update Score
          const scoreBadge = document.getElementById("liveScoreBadge");
          if (scoreBadge) {
            const pct = Math.round((score / questions.length) * 100);
            scoreBadge.textContent = `Score: ${score} / ${questions.length} (${pct}%)`;
          }
        });
      });

      wrapper.appendChild(qCard);
    });

    quizContainer.innerHTML = "";
    quizContainer.appendChild(wrapper);
  }

  // ---------------------------------------------------------
  // 7. Tab 3: Summary Flow
  // ---------------------------------------------------------
  generateSummaryBtn.addEventListener("click", handleGenerateSummary);

  async function handleGenerateSummary() {
    if (documents.length === 0) {
      alert("Please upload at least one document first.");
      return;
    }

    if (!hasApiKey) {
      openApiKeyModal();
      return;
    }

    const summaryType = summaryTypeSelect.value;
    const docIds = Array.from(selectedDocIds);

    generateSummaryBtn.disabled = true;
    generateSummaryBtn.textContent = "Condensing...";

    summaryContainer.innerHTML = `
      <div class="empty-state-card">
        <div class="upload-loader">
          <div class="spinner"></div>
          <span>Synthesizing ${summaryType} summary...</span>
        </div>
      </div>
    `;

    try {
      const res = await fetch("/api/summary", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_ids: docIds,
          summary_type: summaryType,
        }),
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to generate summary");

      renderSummary(data);
    } catch (err) {
      summaryContainer.innerHTML = `
        <div class="empty-state-card">
          <p style="color: var(--error-color);">Failed to generate summary: ${escapeHtml(err.message)}</p>
        </div>
      `;
    } finally {
      generateSummaryBtn.disabled = false;
      generateSummaryBtn.textContent = "Generate summary";
    }
  }

  function renderSummary(summaryData) {
    const summaryHtml = marked.parse(summaryData.summary || "");
    const card = document.createElement("div");
    card.className = "summary-card";

    card.innerHTML = `
      <div class="summary-meta-header">
        <span class="summary-type-tag">${escapeHtml(summaryData.summary_type)} Summary</span>
        <button class="copy-btn" id="copySummaryBtn">Copy text</button>
      </div>
      <div class="summary-text-content">
        ${summaryHtml}
      </div>
    `;

    const copyBtn = card.querySelector("#copySummaryBtn");
    copyBtn.addEventListener("click", () => {
      navigator.clipboard.writeText(summaryData.summary).then(() => {
        copyBtn.textContent = "Copied!";
        setTimeout(() => copyBtn.textContent = "Copy text", 2000);
      });
    });

    summaryContainer.innerHTML = "";
    summaryContainer.appendChild(card);
  }

  // ---------------------------------------------------------
  // 8. API Key Modal Controls
  // ---------------------------------------------------------
  apiKeyBtn.addEventListener("click", openApiKeyModal);
  closeModalBtn.addEventListener("click", closeApiKeyModal);
  
  apiKeyModal.addEventListener("click", (e) => {
    if (e.target === apiKeyModal) closeApiKeyModal();
  });

  saveApiKeyBtn.addEventListener("click", async () => {
    const key = apiKeyInput.value.trim();
    if (!key) {
      showModalMsg("Please enter a valid API key.", "error");
      return;
    }

    try {
      const res = await fetch("/api/set-api-key", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: key }),
      });

      if (!res.ok) throw new Error("Failed to save key");

      hasApiKey = true;
      apiKeyStatusDot.className = "status-dot active";
      apiKeyStatusText.textContent = "Gemini Ready";
      showModalMsg("API Key saved and ready!", "success");
      setTimeout(() => closeApiKeyModal(), 1200);
    } catch (e) {
      showModalMsg(e.message, "error");
    }
  });

  function openApiKeyModal() {
    apiKeyModal.classList.remove("hidden");
    modalStatusMsg.className = "status-msg hidden";
    apiKeyInput.focus();
  }

  function closeApiKeyModal() {
    apiKeyModal.classList.add("hidden");
  }

  function showModalMsg(msg, type) {
    modalStatusMsg.textContent = msg;
    modalStatusMsg.className = `status-msg ${type}`;
  }

  function escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Initialize
  checkStatus();
  fetchDocuments();
});
