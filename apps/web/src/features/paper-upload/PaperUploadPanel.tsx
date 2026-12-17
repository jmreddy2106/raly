import React, { useEffect, useRef, useState } from "react";
import {
  analyzeTextForReview,
  fetchDocumentTypes,
  fetchLocalLlmModels,
  fetchReviewDomains,
  uploadDocumentForReview,
} from "../../services/api";
import type {
  DocumentTypeOption,
  DomainProfileOption,
  LocalLLMOption,
  ReviewResponse,
} from "../../types/raly";

interface PaperUploadPanelProps {
  onReviewStart?: () => void;
  onReviewComplete: (review: ReviewResponse) => void;
}

type InputMode = "file" | "text";

const ACCEPTED_EXTENSIONS = ".pdf,.md,.txt,.doc,.docx,.rtf,.tex,.html,.htm";
const TEXT_READABLE_EXTENSIONS = new Set(["md", "txt", "tex", "html", "htm"]);

function getExtension(filename: string): string {
  const parts = filename.toLowerCase().split(".");
  return parts.length > 1 ? parts[parts.length - 1] : "";
}

function sanitizePaperId(filename: string): string {
  return (
    filename
      .replace(/\.[^/.]+$/, "")
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9-_]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 30) || "uploaded-paper"
  );
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const PaperUploadPanel: React.FC<PaperUploadPanelProps> = ({
  onReviewStart,
  onReviewComplete,
}) => {
  const [mode, setMode] = useState<InputMode>("file");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [paperId, setPaperId] = useState("uploaded-paper");
  const [pastedText, setPastedText] = useState("");
  const [totalPages, setTotalPages] = useState(4);
  const [paidAccess] = useState(true);
  const [checkSimilarity, setCheckSimilarity] = useState(true);
  const [llmModels, setLlmModels] = useState<LocalLLMOption[]>([
    {
      id: "heuristic:default",
      provider: "heuristic",
      model: "default",
      label: "Fast Enterprise Heuristic (Domain-Aware, Instant)",
    },
  ]);
  const [selectedLlm, setSelectedLlm] = useState("heuristic:default");
  const [domains, setDomains] = useState<DomainProfileOption[]>([
    {
      id: "auto",
      label: "Auto-Detect Domain",
      description: "Automatically infer the research field from manuscript terminology.",
      criteria: [],
    },
  ]);
  const [selectedDomain, setSelectedDomain] = useState("auto");
  const [documentTypes, setDocumentTypes] = useState<DocumentTypeOption[]>([
    {
      id: "research_paper",
      label: "Research Paper",
      description:
        "Original empirical/theoretical paper (Abstract, Introduction, Literature/Related Work, Methodology, Results & Discussions, References).",
      expected_sections: ["abstract", "introduction", "related_work", "methodology", "results", "conclusion", "references"],
      is_default: true,
    },
    {
      id: "term_paper",
      label: "Term Paper / Course Essay",
      description: "Academic course paper or analytical essay.",
      expected_sections: ["introduction", "related_work", "conclusion", "references"],
    },
    {
      id: "thesis",
      label: "Thesis / Dissertation",
      description: "Multi-chapter degree manuscript.",
      expected_sections: ["abstract", "introduction", "related_work", "methodology", "results", "conclusion", "references"],
    },
    {
      id: "survey_review",
      label: "Survey / Literature Review",
      description: "Systematic review or literature survey.",
      expected_sections: ["abstract", "introduction", "related_work", "conclusion", "references"],
    },
    {
      id: "technical_report",
      label: "Technical Report / Whitepaper",
      description: "Engineering or institutional report.",
      expected_sections: ["abstract", "introduction", "methodology", "results", "conclusion"],
    },
    {
      id: "auto",
      label: "Auto-Detect Manuscript Type",
      description: "Automatically infer manuscript type from sections and cues.",
      expected_sections: [],
    },
  ]);
  const [selectedDocumentType, setSelectedDocumentType] = useState("research_paper");
  const [loadingModels, setLoadingModels] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadModels = async () => {
    setLoadingModels(true);
    try {
      const [modelsData, domainsData, docTypesData] = await Promise.all([
        fetchLocalLlmModels(),
        fetchReviewDomains().catch(() => ({ domains: [] })),
        fetchDocumentTypes().catch(() => ({ document_types: [] })),
      ]);
      if (modelsData.models.length > 0) {
        setLlmModels(modelsData.models);
      }
      if (domainsData.domains.length > 0) {
        setDomains(domainsData.domains);
      }
      if (docTypesData.document_types.length > 0) {
        setDocumentTypes(docTypesData.document_types);
      }
    } catch {
      // Keep default heuristic option if API unreachable
    } finally {
      setLoadingModels(false);
    }
  };

  useEffect(() => {
    void loadModels();
  }, []);

  const handleFileSelected = (file: File | null) => {
    if (!file) return;
    setSelectedFile(file);
    setPaperId(sanitizePaperId(file.name));
    setError(null);
    onReviewStart?.();
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0] ?? null;
    handleFileSelected(file);
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);

    if (!selectedLlm) {
      setError("Please select a Local LLM model before running the quality review.");
      return;
    }

    if (mode === "file") {
      if (!selectedFile) {
        setError("Please select or drop a manuscript file to analyze.");
        return;
      }
      setLoading(true);
      onReviewStart?.();
      try {
        const ext = getExtension(selectedFile.name);
        if (TEXT_READABLE_EXTENSIONS.has(ext)) {
          const text = await selectedFile.text();
          const estimatedPages = Math.max(1, Math.ceil(text.length / 2800));
          const review = await analyzeTextForReview(
            paperId,
            text,
            estimatedPages,
            paidAccess,
            checkSimilarity,
            selectedLlm,
            selectedDomain,
            selectedDocumentType
          );
          onReviewComplete(review);
        } else {
          const review = await uploadDocumentForReview(
            selectedFile,
            paperId,
            paidAccess,
            checkSimilarity,
            selectedLlm,
            selectedDomain,
            selectedDocumentType
          );
          onReviewComplete(review);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to analyze document.");
      } finally {
        setLoading(false);
      }
      return;
    }

    if (!pastedText.trim()) {
      setError("Please paste manuscript text before running the review.");
      return;
    }
    setLoading(true);
    try {
      const review = await analyzeTextForReview(
        paperId,
        pastedText,
        totalPages,
        paidAccess,
        checkSimilarity,
        selectedLlm,
        selectedDomain,
        selectedDocumentType
      );
      onReviewComplete(review);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze manuscript text.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="card upload-panel">
      <div className="panel-header">
        <div>
          <h2>
            <i className="bi bi-file-earmark-medical text-primary me-2" />
            Submit Manuscript for Quality Review
          </h2>
          <p className="muted">
            Evaluate manuscripts across 6 weighted dimensions and a 1–5 evidence-backed questionnaire.
          </p>
        </div>
        <div className="segmented-control" role="tablist" aria-label="Manuscript input mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "file"}
            className={`seg-btn ${mode === "file" ? "active" : ""}`}
            onClick={() => {
              setMode("file");
              setError(null);
            }}
          >
            <i className="bi bi-cloud-arrow-up me-1" /> Upload Document
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "text"}
            className={`seg-btn ${mode === "text" ? "active" : ""}`}
            onClick={() => {
              setMode("text");
              setError(null);
            }}
          >
            <i className="bi bi-card-text me-1" /> Paste Manuscript Text
          </button>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="upload-form">
        {mode === "file" ? (
          <div
            className={`dropzone ${isDragging ? "dragging" : ""} ${selectedFile ? "has-file" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPTED_EXTENSIONS}
              className="sr-only"
              onChange={(e) => handleFileSelected(e.target.files?.[0] ?? null)}
            />
            {selectedFile ? (
              <div className="dropzone-selected">
                <span className="file-pill">Selected File</span>
                <strong>{selectedFile.name}</strong>
                <span className="muted">{formatBytes(selectedFile.size)} — Click or drop to replace</span>
              </div>
            ) : (
              <div className="dropzone-empty">
                <div className="drop-icon" aria-hidden="true">↑</div>
                <strong>Drag &amp; drop your manuscript here, or click to browse</strong>
                <span className="muted">
                  Accepts {ACCEPTED_EXTENSIONS.split(",").join(", ")}
                </span>
              </div>
            )}
          </div>
        ) : (
          <div className="text-input-group">
            <div className="field-row">
              <label className="field">
                <span>Estimated Total Pages</span>
                <input
                  type="number"
                  min={1}
                  max={500}
                  value={totalPages}
                  onChange={(e) => setTotalPages(Math.max(1, Number(e.target.value) || 1))}
                />
              </label>
            </div>
            <label className="field">
              <span>Manuscript Text</span>
              <textarea
                rows={9}
                placeholder="Paste abstract, introduction, methodology, experiments, results, and references..."
                value={pastedText}
                onChange={(e) => setPastedText(e.target.value)}
              />
            </label>
          </div>
        )}

        <div className="form-controls-grid">
          <label className="field">
            <span>Paper Identifier ({paperId.length}/30 chars)</span>
            <input
              type="text"
              value={paperId}
              maxLength={30}
              onChange={(e) => setPaperId(e.target.value.slice(0, 30))}
              placeholder="e.g. arxiv-2501-01234"
            />
          </label>

          <label className="field">
            <span>Manuscript / Document Type (Default: Research Paper)</span>
            <select
              value={selectedDocumentType}
              onChange={(e) => setSelectedDocumentType(e.target.value)}
              style={{ width: "100%", padding: "0.55rem 0.65rem", borderRadius: "8px", border: "1px solid #cbd5e1" }}
            >
              {documentTypes.map((dt) => (
                <option key={dt.id} value={dt.id}>
                  {dt.label}{dt.is_default ? " (Default)" : ""}
                </option>
              ))}
            </select>
            <span className="muted" style={{ fontSize: "0.8rem" }}>
              {documentTypes.find((dt) => dt.id === selectedDocumentType)?.description}
            </span>
          </label>

          <label className="field">
            <span>Research Domain / Field Context</span>
            <select
              value={selectedDomain}
              onChange={(e) => setSelectedDomain(e.target.value)}
              style={{ width: "100%", padding: "0.55rem 0.65rem", borderRadius: "8px", border: "1px solid #cbd5e1" }}
            >
              {domains.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.label}
                </option>
              ))}
            </select>
            <span className="muted" style={{ fontSize: "0.8rem" }}>
              {domains.find((d) => d.id === selectedDomain)?.description}
            </span>
          </label>

          <label className="field">
            <span>Review Engine (Fast Domain Heuristics or Optional Local LLM)</span>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <select
                required
                value={selectedLlm}
                onChange={(e) => {
                  setSelectedLlm(e.target.value);
                  setError(null);
                }}
                style={{ flex: 1, padding: "0.55rem 0.65rem", borderRadius: "8px", border: "1px solid #cbd5e1" }}
              >
                {llmModels.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => void loadModels()}
                disabled={loadingModels}
              >
            {loadingModels ? (
                  <i className="bi bi-arrow-repeat" />
                ) : (
                  <>
                    <i className="bi bi-arrow-clockwise me-1" />
                    Refresh
                  </>
                )}
              </button>
            </div>
            {llmModels.length <= 1 && (
              <span className="muted" style={{ fontSize: "0.8rem" }}>
                No local LLM models detected yet. Run <code>ollama pull llama3.2</code> (or start LM Studio) and click Refresh.
              </span>
            )}
          </label>

          <div className="toggles-group">
            <label className="toggle-card">
              <input
                type="checkbox"
                checked={checkSimilarity}
                onChange={(e) => setCheckSimilarity(e.target.checked)}
              />
              <div>
                <strong>Check Corpus Similarity</strong>
                <span className="muted">
                  Compare against indexed pgvector corpus (similarity is not proof of plagiarism).
                </span>
              </div>
            </label>
          </div>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            <strong>Review Error:</strong> {error}
          </div>
        )}

        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? (
              <>
                <span className="spinner" aria-hidden="true" />
                Analyzing Manuscript...
              </>
            ) : (
              <>
                <i className="bi bi-stars me-1" />
                Run Quality Review
              </>
            )}
          </button>
        </div>
      </form>
    </section>
  );
};
