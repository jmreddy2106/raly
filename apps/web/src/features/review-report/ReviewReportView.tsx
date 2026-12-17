import React, { useMemo, useState } from "react";
import {
  getReviewPdfDownloadUrl,
  resolveSimilarityMatchUrl,
  submitEditorDecision,
} from "../../services/api";
import type {
  DimensionBreakdown,
  EditorDecisionType,
  QuestionReviewResponse,
  ReviewResponse,
} from "../../types/raly";

interface ReviewReportViewProps {
  review: ReviewResponse;
}

const DECISION_LABELS: Record<EditorDecisionType, string> = {
  accept: "Accept",
  minor_revision: "Minor Revision",
  major_revision: "Major Revision",
  reject: "Reject",
};

function bandClass(band: string | null | undefined): string {
  switch (band) {
    case "Excellent":
      return "band-excellent";
    case "Good":
      return "band-good";
    case "Needs improvement":
      return "band-needs-improvement";
    case "Weak":
      return "band-weak";
    case "Major concerns":
      return "band-major-concerns";
    default:
      return "band-neutral";
  }
}

function formatScore(score: number | null | undefined): string {
  if (score === null || score === undefined) return "N/A";
  return score.toFixed(1);
}

function formatTimestamp(ts: string): string {
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return ts;
  return date.toLocaleString();
}

export const ReviewReportView: React.FC<ReviewReportViewProps> = ({ review }) => {
  const [selectedDimension, setSelectedDimension] = useState<string>("all");
  const [selectedDecision, setSelectedDecision] = useState<EditorDecisionType>(
    review.editor_decision || review.suggested_decision || "minor_revision"
  );
  const [editorNotes, setEditorNotes] = useState<string>(review.editor_notes || "");
  const [authorEmail, setAuthorEmail] = useState<string>("");
  const [savedDecision, setSavedDecision] = useState<EditorDecisionType | null>(
    review.editor_decision || null
  );
  const [savingDecision, setSavingDecision] = useState(false);
  const [decisionMessage, setDecisionMessage] = useState<string | null>(null);
  const [copiedSummary, setCopiedSummary] = useState(false);

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(review, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${review.paper_id}-${review.review_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadMarkdown = () => {
    const lines = [
      `# Raly Review Report: ${review.paper_id}`,
      `- **Review ID**: ${review.review_id}`,
      `- **Overall Score**: ${formatScore(review.overall_score)} / 100 (${review.grade || "Unscored"})`,
      review.document_type_context
        ? `- **Document Type**: ${review.document_type_context.effective_label} (Detected: ${review.document_type_context.detected_label}, ${Math.round(review.document_type_context.confidence * 100)}% confidence)`
        : "",
      review.domain_context
        ? `- **Domain**: ${review.domain_context.domain_label} (${review.domain_context.detection_mode}, ${review.domain_context.coverage_percent}% criteria coverage)`
        : "",
      `- **Suggested Decision**: ${review.suggested_decision || "N/A"}`,
      "",
      "## Strengths",
      ...review.strengths.map((s) => `- ${s}`),
      "",
      "## Weaknesses",
      ...review.weaknesses.map((w) => `- ${w}`),
      "",
      "## Recommendations",
      ...review.recommendations.map((r) => `- ${r}`),
    ].filter(Boolean);
    const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${review.paper_id}-${review.review_id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCopySummary = async () => {
    const text = [
      `Paper: ${review.paper_id} | Score: ${formatScore(review.overall_score)}/100 (${review.grade || "Unscored"})`,
      review.domain_context ? `Domain: ${review.domain_context.domain_label} (${review.domain_context.coverage_percent}% coverage)` : "",
      `Strengths:\n${review.strengths.map((s) => `- ${s}`).join("\n")}`,
      `Weaknesses:\n${review.weaknesses.map((w) => `- ${w}`).join("\n")}`,
      `Recommendations:\n${review.recommendations.map((r) => `- ${r}`).join("\n")}`,
    ]
      .filter(Boolean)
      .join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedSummary(true);
      setTimeout(() => setCopiedSummary(false), 2000);
    } catch {
      // Clipboard API unavailable
    }
  };

  const handleSaveDecision = async () => {
    setSavingDecision(true);
    setDecisionMessage(null);
    try {
      const updated = await submitEditorDecision(
        review.review_id,
        selectedDecision,
        editorNotes,
        authorEmail.trim() || undefined
      );
      setSavedDecision(updated.editor_decision || selectedDecision);
      const emailInfo = updated.email_notification
        ? ` Email notification ${updated.email_notification.status} (${updated.email_notification.provider}) to ${updated.email_notification.to}.`
        : "";
      setDecisionMessage(`Saved final decision: ${DECISION_LABELS[selectedDecision]}.${emailInfo}`);
    } catch (err) {
      setDecisionMessage(err instanceof Error ? err.message : "Failed to save decision");
    } finally {
      setSavingDecision(false);
    }
  };

  const dimensionEntries = useMemo(
    () => Object.entries(review.dimensions) as Array<[string, DimensionBreakdown]>,
    [review.dimensions]
  );

  const filteredQuestions = useMemo(() => {
    if (selectedDimension === "all") return review.question_responses;
    return review.question_responses.filter(
      (q) => q.review_dimension === selectedDimension
    );
  }, [review.question_responses, selectedDimension]);

  return (
    <div className="review-report">
      {/* Calibration Disclaimer Banner */}
      <div className="alert alert-warning" role="note">
        <strong>Calibration Disclaimer:</strong>{" "}
        {review.calibration_disclaimer ||
          "These bands should be calibrated against human-reviewed papers before being used in production. They are not equivalent to journal acceptance probabilities."}
      </div>

      {/* Top Overview + SaaS Metering */}
      <div className="report-hero-grid">
        <section className="card score-hero-card">
          <div className="score-hero-header">
            <div>
              <span className="eyebrow">Overall Manuscript Quality</span>
              <h2>{review.paper_id}</h2>
              <p className="muted mono">
                Review ID: {review.review_id} · Rubric: {review.rubric_version} · Status: {review.status}
              </p>
            </div>
            <span className={`band-badge ${bandClass(review.grade)}`}>
              {review.grade || "Unscored"}
            </span>
          </div>

          <div className="score-display-row">
            <div className="score-circle">
              <span className="score-value">{formatScore(review.overall_score)}</span>
              <span className="score-max">/ 100</span>
            </div>
            <div className="score-bands-legend">
              <div className="legend-title">Descriptive Assessment Bands</div>
              <div className="legend-chips">
                <span className="band-badge band-excellent">90–100 Excellent</span>
                <span className="band-badge band-good">75–89 Good</span>
                <span className="band-badge band-needs-improvement">60–74 Needs improvement</span>
                <span className="band-badge band-weak">40–59 Weak</span>
                <span className="band-badge band-major-concerns">&lt;40 Major concerns</span>
              </div>
            </div>
          </div>
        </section>

        <section className="card metering-card">
          <div className="metering-header">
            <span className="eyebrow">Full-Paper Scan &amp; Editor Decision</span>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
              <span className="tier-pill paid">Full Paper ({review.analyzed_pages}/{review.total_pages} pages)</span>
              <a
                href={getReviewPdfDownloadUrl(review.review_id)}
                target="_blank"
                rel="noreferrer"
                className="btn btn-primary btn-sm"
                style={{ textDecoration: "none" }}
              >
                <i className="bi bi-file-earmark-pdf me-1" />
                Download .pdf
              </a>
              <button
                type="button"
                className="btn btn-outline-secondary btn-sm"
                onClick={handleDownloadMarkdown}
              >
                <i className="bi bi-filetype-md me-1" />
                Export .md
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary btn-sm"
                onClick={handleDownloadJson}
              >
                <i className="bi bi-filetype-json me-1" />
                Export .json
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary btn-sm"
                onClick={() => void handleCopySummary()}
              >
                <i className={`bi ${copiedSummary ? "bi-check2" : "bi-clipboard"} me-1`} />
                {copiedSummary ? "Copied!" : "Copy Summary"}
              </button>
            </div>
          </div>
          <div className="metering-grid">
            <div className="metric-box">
              <span className="metric-label">Total Pages</span>
              <strong className="metric-num">{review.total_pages}</strong>
            </div>
            <div className="metric-box">
              <span className="metric-label">Analyzed Pages</span>
              <strong className="metric-num">{review.analyzed_pages}</strong>
            </div>
            <div className="metric-box">
              <span className="metric-label">AI Advisory</span>
              <strong className="metric-num" style={{ fontSize: "0.95rem" }}>
                {review.suggested_decision ? DECISION_LABELS[review.suggested_decision] : "—"}
              </strong>
            </div>
            <div className="metric-box">
              <span className="metric-label">Final Decision</span>
              <strong className="metric-num" style={{ fontSize: "0.95rem" }}>
                {savedDecision ? DECISION_LABELS[savedDecision] : "Pending"}
              </strong>
            </div>
          </div>

          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.75rem" }}>
            {(["accept", "minor_revision", "major_revision", "reject"] as EditorDecisionType[]).map(
              (opt) => (
                <button
                  key={opt}
                  type="button"
                  className={`nav-tab ${selectedDecision === opt ? "active" : ""}`}
                  onClick={() => setSelectedDecision(opt)}
                >
                  {DECISION_LABELS[opt]}
                </button>
              )
            )}
          </div>
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.6rem" }}>
            <input
              type="email"
              value={authorEmail}
              onChange={(e) => setAuthorEmail(e.target.value)}
              placeholder="Author email (optional, sends decision email)..."
              style={{ flex: "1 1 200px", padding: "0.45rem 0.65rem", borderRadius: "8px", border: "1px solid #cbd5e1" }}
            />
            <input
              type="text"
              value={editorNotes}
              onChange={(e) => setEditorNotes(e.target.value)}
              placeholder="Optional editor notes for authors..."
              style={{ flex: "2 1 240px", padding: "0.45rem 0.65rem", borderRadius: "8px", border: "1px solid #cbd5e1" }}
            />
            <button
              type="button"
              className="btn-primary"
              onClick={handleSaveDecision}
              disabled={savingDecision}
            >
              {savingDecision ? "Saving..." : "Record Decision & Notify"}
            </button>
          </div>
          {decisionMessage && <p className="muted" style={{ marginTop: "0.4rem" }}>{decisionMessage}</p>}
        </section>
      </div>

      {/* Document Type Classification & Sections */}
      {review.document_type_context && (
        <section className="card">
          <div className="section-heading">
            <div>
              <h3>
                <i className="bi bi-file-earmark-text text-primary me-2" />
                Manuscript Type: {review.document_type_context.effective_label}
              </h3>
              <span className="muted small">
                Mode: {review.document_type_context.detection_mode} · Auto-Detected:{" "}
                <strong>{review.document_type_context.detected_label}</strong> (
                {Math.round(review.document_type_context.confidence * 100)}% confidence)
              </span>
            </div>
            <span
              className={`band-badge ${
                review.document_type_context.matches_selected ? "band-good" : "band-needs-improvement"
              }`}
            >
              {review.document_type_context.matches_selected
                ? "Structure Matches Type"
                : `Looks like ${review.document_type_context.detected_label}`}
            </span>
          </div>

          {review.document_type_context.type_signals.length > 0 && (
            <ul style={{ margin: "0.5rem 0 0", paddingLeft: "1.1rem" }}>
              {review.document_type_context.type_signals.map((sig, idx) => (
                <li key={idx} className="small muted">
                  {sig}
                </li>
              ))}
            </ul>
          )}

          <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", marginTop: "0.6rem" }}>
            {review.document_type_context.matched_sections.map((sec) => (
              <span key={sec} className="band-badge small band-good">
                ✓ {sec.replace("_", " ")}
              </span>
            ))}
            {review.document_type_context.missing_sections.map((sec) => (
              <span key={`miss-${sec}`} className="band-badge small band-weak">
                Missing: {sec.replace("_", " ")}
              </span>
            ))}
          </div>
        </section>
      )}

      {/* Domain Context & Manuscript Profile */}
      {review.domain_context && (
        <section className="card">
          <div className="section-heading">
            <div>
              <h3>
            <i className="bi bi-compass text-primary me-2" />
            Domain Context: {review.domain_context.domain_label}
          </h3>
              <span className="muted small">
                Mode: {review.domain_context.detection_mode} · Confidence:{" "}
                {Math.round(review.domain_context.confidence * 100)}% · Domain Criteria Coverage:{" "}
                {review.domain_context.coverage_percent}%
              </span>
            </div>
            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
              <span className="band-badge band-good">
                {review.domain_context.manuscript_stats.word_count} words
              </span>
              <span className="band-badge band-neutral">
                {review.domain_context.manuscript_stats.citation_markers} citations
              </span>
              <span className="band-badge band-neutral">
                {review.domain_context.manuscript_stats.quantitative_values} quant metrics
              </span>
            </div>
          </div>

          {review.domain_context.matched_keywords.length > 0 && (
            <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
              {review.domain_context.matched_keywords.map((kw) => (
                <span key={kw} className="band-badge small band-neutral">
                  {kw}
                </span>
              ))}
            </div>
          )}

          <div className="dimensions-grid" style={{ marginTop: "0.75rem" }}>
            <div className="dimension-card">
              <strong>Domain Criteria Met ({review.domain_context.criteria_met.length})</strong>
              <ul style={{ margin: "0.4rem 0 0", paddingLeft: "1.1rem" }}>
                {review.domain_context.criteria_met.length === 0 ? (
                  <li className="muted small">No domain-specific criteria detected yet.</li>
                ) : (
                  review.domain_context.criteria_met.map((c) => (
                    <li key={c.id} className="small" style={{ marginBottom: "0.25rem" }}>
                      <strong>{c.label}</strong> (<code>{c.matched_term}</code>)
                    </li>
                  ))
                )}
              </ul>
            </div>
            <div className="dimension-card">
              <strong>Domain Gaps ({review.domain_context.criteria_missing.length})</strong>
              <ul style={{ margin: "0.4rem 0 0", paddingLeft: "1.1rem" }}>
                {review.domain_context.criteria_missing.length === 0 ? (
                  <li className="muted small">All domain criteria satisfied.</li>
                ) : (
                  review.domain_context.criteria_missing.map((c) => (
                    <li key={c.id} className="small" style={{ marginBottom: "0.25rem" }}>
                      <strong>{c.label}</strong> ({c.severity}) — {c.recommendation}
                    </li>
                  ))
                )}
              </ul>
            </div>
          </div>
        </section>
      )}

      {/* 6 Dimension Scores */}
      <section className="card">
        <div className="section-heading">
          <h3>
            <i className="bi bi-bar-chart-line text-primary me-2" />
            Dimension Breakdown ({dimensionEntries.length} Dimensions)
          </h3>
          <span className="muted">Weighted contribution to overall 0–100 score</span>
        </div>
        <div className="dimensions-grid">
          {dimensionEntries.map(([key, dim]) => {
            const pct = dim.score ?? 0;
            return (
              <div key={key} className="dimension-card">
                <div className="dimension-top">
                  <div>
                    <strong>{dim.label || key}</strong>
                    <div className="muted small">
                      Weight: {dim.percentage_weight}% · Contribution: {dim.weighted_contribution} pts
                    </div>
                  </div>
                  <div className="dimension-score-col">
                    <span className="dim-score">{formatScore(dim.score)}</span>
                    <span className={`band-badge small ${bandClass(dim.band)}`}>{dim.band}</span>
                  </div>
                </div>
                <div className="progress-track" aria-label={`${dim.label} score ${pct}%`}>
                  <div
                    className={`progress-fill ${bandClass(dim.band)}`}
                    style={{ width: `${Math.max(0, Math.min(100, pct))}%` }}
                  />
                </div>
                {dim.summary && <p className="muted small dim-summary">{dim.summary}</p>}
                <div className="dim-meta muted small">
                  <span>Questions: {dim.applicable_questions}</span>
                  <span>Confidence: {(dim.confidence * 100).toFixed(0)}%</span>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Strengths, Weaknesses, Recommendations */}
      <div className="swr-grid">
        <section className="card">
          <h3>
            <i className="bi bi-check-circle-fill text-success me-2" />
            Strengths
          </h3>
          {review.strengths.length > 0 ? (
            <ul className="bullet-list positive">
              {review.strengths.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">No specific strengths recorded.</p>
          )}
        </section>

        <section className="card">
          <h3>
            <i className="bi bi-exclamation-circle-fill text-danger me-2" />
            Weaknesses
          </h3>
          {review.weaknesses.length > 0 ? (
            <ul className="bullet-list negative">
              {review.weaknesses.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">No specific weaknesses recorded.</p>
          )}
        </section>

        <section className="card">
          <h3>Recommendations</h3>
          {review.recommendations.length > 0 ? (
            <ul className="bullet-list action">
              {review.recommendations.map((item, idx) => (
                <li key={idx}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">No recommendations recorded.</p>
          )}
        </section>
      </div>

      {/* 14-Field Per-Question Review Cards */}
      <section className="card">
        <div className="section-heading">
          <div>
            <h3>14-Field Questionnaire Evidence ({filteredQuestions.length})</h3>
            <span className="muted">
              Standardized 1–5 Likert scoring with page/section citations and supporting DOIs
            </span>
          </div>
          <label className="inline-filter">
            <span className="muted small">Filter Dimension:</span>
            <select
              value={selectedDimension}
              onChange={(e) => setSelectedDimension(e.target.value)}
            >
              <option value="all">All Dimensions ({review.question_responses.length})</option>
              {dimensionEntries.map(([key, dim]) => (
                <option key={key} value={key}>
                  {dim.label || key}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="questions-list">
          {filteredQuestions.map((q: QuestionReviewResponse) => (
            <article key={q.question_id} className="question-card">
              <div className="question-header">
                <div className="question-badges">
                  <span className="qid-badge">{q.question_id}</span>
                  <span className="dim-pill">{q.review_dimension}</span>
                  <span className={`band-badge small ${bandClass(q.assessment_status)}`}>
                    {q.assessment_status}
                  </span>
                </div>
                <div className="likert-score">
                  Score: <strong>{q.score !== null ? `${q.score} / 5` : "N/A"}</strong>
                </div>
              </div>

              <h4 className="question-text">{q.question_text}</h4>

              <blockquote className="evidence-quote">
                <span className="quote-label">Evidence Quote:</span> {q.evidence_quote || "No quote extracted."}
              </blockquote>

              <div className="question-rec">
                <strong>Recommendation:</strong> {q.recommendation}
              </div>

              <div className="question-meta-grid">
                <span>
                  <strong>Paper ID:</strong> <code>{q.paper_id}</code>
                </span>
                <span>
                  <strong>Page:</strong> {q.page_number ?? "—"}
                </span>
                <span>
                  <strong>Section:</strong> {q.section_name || "—"}
                </span>
                <span>
                  <strong>Confidence:</strong> {(q.confidence * 100).toFixed(0)}%
                </span>
                <span>
                  <strong>Model:</strong> <code>{q.model_version}</code>
                </span>
                <span>
                  <strong>Reviewed:</strong> {formatTimestamp(q.review_timestamp)}
                </span>
              </div>

              {q.supporting_source_dois.length > 0 && (
                <div className="doi-chips">
                  <span className="muted small">Supporting DOIs:</span>
                  {q.supporting_source_dois.map((doi) => (
                    <span key={doi} className="doi-chip">
                      {doi}
                    </span>
                  ))}
                </div>
              )}
            </article>
          ))}
        </div>
      </section>

      {/* Corpus Similarity Matches */}
      <section className="card">
        <div className="section-heading">
          <h3>
            <i className="bi bi-intersect text-primary me-2" />
            Corpus Similarity Matches ({review.similarity_matches.length})
          </h3>
          <span className="similarity-disclaimer">
            Note: Semantic/textual similarity is not proof of plagiarism.
          </span>
        </div>

        {review.similarity_matches.length === 0 ? (
          <p className="muted">
            No corpus similarity matches found (or similarity checking was disabled).
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Matched Paper ID</th>
                  <th>Chunk ID</th>
                  <th>Similarity Score</th>
                  <th>Page</th>
                  <th>Interpretation Note</th>
                </tr>
              </thead>
              <tbody>
                {review.similarity_matches.map((match, idx) => {
                  const matchUrl = resolveSimilarityMatchUrl(match.paper_id, match.url);
                  return (
                    <tr key={`${match.chunk_id}-${idx}`}>
                      <td>
                        <a
                          href={matchUrl}
                          target="_blank"
                          rel="noreferrer"
                          style={{ fontWeight: 600, color: "#2563eb", textDecoration: "underline" }}
                        >
                          <code>{match.paper_id}</code> ↗
                        </a>
                        {match.title && (
                          <div className="muted small" style={{ marginTop: "0.2rem" }}>
                            {match.title}
                          </div>
                        )}
                      </td>
                      <td><code>{match.chunk_id}</code></td>
                      <td><strong>{(match.score * 100).toFixed(1)}%</strong> ({match.score.toFixed(4)})</td>
                      <td>{match.page_number ?? "—"}</td>
                      <td className="muted">
                        {match.note || "Semantic/textual similarity; not proof of plagiarism."}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
