import React, { useMemo, useState } from "react";
import type { DimensionBreakdown, QuestionReviewResponse, ReviewResponse } from "../../types/raly";

interface ReviewReportViewProps {
  review: ReviewResponse;
}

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
            <span className="eyebrow">SaaS Page Metering</span>
            <span className={`tier-pill ${review.billing_tier === "pay_as_you_go" ? "paid" : "free"}`}>
              {review.billing_tier === "pay_as_you_go" ? "Pay-as-you-go" : "Free Tier"}
            </span>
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
              <span className="metric-label">Free Pages Used</span>
              <strong className="metric-num">{review.free_pages_used}</strong>
            </div>
            <div className="metric-box">
              <span className="metric-label">Billable Pages</span>
              <strong className="metric-num">{review.billable_pages}</strong>
            </div>
          </div>
          <p className="muted metering-note">
            First 2 pages are included free. Enable <em>Pay-as-you-go</em> to analyze full manuscripts.
          </p>
        </section>
      </div>

      {/* 6 Dimension Scores */}
      <section className="card">
        <div className="section-heading">
          <h3>Dimension Breakdown ({dimensionEntries.length} Dimensions)</h3>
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
          <h3>Strengths</h3>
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
          <h3>Weaknesses</h3>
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
          <h3>Corpus Similarity Matches ({review.similarity_matches.length})</h3>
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
                {review.similarity_matches.map((match, idx) => (
                  <tr key={`${match.chunk_id}-${idx}`}>
                    <td><code>{match.paper_id}</code></td>
                    <td><code>{match.chunk_id}</code></td>
                    <td><strong>{(match.score * 100).toFixed(1)}%</strong> ({match.score.toFixed(4)})</td>
                    <td>{match.page_number ?? "—"}</td>
                    <td className="muted">
                      {match.note || "Semantic/textual similarity; not proof of plagiarism."}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
