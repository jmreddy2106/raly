import React, { useRef, useState } from "react";
import { analyzeTextForReview, uploadDocumentForReview } from "../../services/api";
import type { ReviewResponse } from "../../types/raly";

interface PaperUploadPanelProps {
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
  return filename
    .replace(/\.[^/.]+$/, "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9-_]+/g, "-")
    .replace(/^-+|-+$/g, "") || "uploaded-paper";
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const PaperUploadPanel: React.FC<PaperUploadPanelProps> = ({ onReviewComplete }) => {
  const [mode, setMode] = useState<InputMode>("file");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [paperId, setPaperId] = useState("uploaded-paper");
  const [pastedText, setPastedText] = useState("");
  const [totalPages, setTotalPages] = useState(4);
  const [paidAccess, setPaidAccess] = useState(false);
  const [checkSimilarity, setCheckSimilarity] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFileSelected = (file: File | null) => {
    if (!file) return;
    setSelectedFile(file);
    setPaperId(sanitizePaperId(file.name));
    setError(null);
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

    if (mode === "file") {
      if (!selectedFile) {
        setError("Please select or drop a manuscript file to analyze.");
        return;
      }
      setLoading(true);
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
            checkSimilarity
          );
          onReviewComplete(review);
        } else {
          const review = await uploadDocumentForReview(
            selectedFile,
            paperId,
            paidAccess,
            checkSimilarity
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
        checkSimilarity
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
          <h2>Submit Manuscript for Quality Review</h2>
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
            Upload Document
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
            Paste Manuscript Text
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
            <span>Paper Identifier</span>
            <input
              type="text"
              value={paperId}
              onChange={(e) => setPaperId(e.target.value)}
              placeholder="e.g. arxiv-2501-01234"
            />
          </label>

          <div className="toggles-group">
            <label className="toggle-card">
              <input
                type="checkbox"
                checked={paidAccess}
                onChange={(e) => setPaidAccess(e.target.checked)}
              />
              <div>
                <strong>{paidAccess ? "Pay-as-you-go (Full paper)" : "Free tier (First 2 pages)"}</strong>
                <span className="muted">
                  {paidAccess
                    ? "Analyze all pages beyond the 2-page free allowance."
                    : "Analyze up to 2 pages free; remaining pages are metered."}
                </span>
              </div>
            </label>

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
              "Run Quality Review"
            )}
          </button>
        </div>
      </form>
    </section>
  );
};
