import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { AuthorGraphPanel } from "./features/author-graph/AuthorGraphPanel";
import { PaperSearchPanel } from "./features/paper-search/PaperSearchPanel";
import { PaperUploadPanel } from "./features/paper-upload/PaperUploadPanel";
import { ReviewReportView } from "./features/review-report/ReviewReportView";
import { fetchRubric } from "./services/api";
import "bootstrap/dist/css/bootstrap.min.css";
import "bootstrap-icons/font/bootstrap-icons.css";
import "./styles.css";
import type { ReviewResponse, RubricResponse } from "./types/raly";

type NavTab = "review" | "search" | "authors" | "rubric";

const RubricPanel: React.FC = () => {
  const [rubric, setRubric] = useState<RubricResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchRubric()
      .then((data) => {
        if (active) {
          setRubric(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load scoring rubric.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <section className="card">
        <p className="muted">Loading scoring rubric from API...</p>
      </section>
    );
  }

  if (error || !rubric) {
    return (
      <section className="card">
        <div className="alert alert-error" role="alert">
          {error || "Scoring rubric unavailable."}
        </div>
      </section>
    );
  }

  return (
    <div className="review-report">
      <div className="alert alert-warning" role="note">
        <strong>Calibration Disclaimer:</strong> {rubric.calibration_disclaimer}
      </div>

      <section className="card">
        <div className="section-heading">
          <div>
            <h2>Scoring Rubric ({rubric.rubric_version})</h2>
            <p className="muted">
              Normalized 6-dimension weights and SaaS freemium page allowance (
              {rubric.free_page_allowance} free pages per manuscript).
            </p>
          </div>
          <span className="tier-pill paid">Raw Weight Sum: {rubric.raw_weight_sum}</span>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Dimension Key</th>
                <th>Label</th>
                <th>Suggested Weight</th>
                <th>Percentage Weight</th>
                <th>Normalized Weight</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(rubric.dimensions).map(([key, dim]) => (
                <tr key={key}>
                  <td><code>{key}</code></td>
                  <td><strong>{dim.label}</strong></td>
                  <td>{dim.suggested_weight}</td>
                  <td><strong>{dim.percentage_weight}%</strong></td>
                  <td>{dim.normalized_weight}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {rubric.descriptive_bands.length > 0 && (
        <section className="card">
          <h3>Descriptive Assessment Bands</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Band</th>
                  <th>Score Range</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {rubric.descriptive_bands.map((b, idx) => (
                  <tr key={`${b.band}-${idx}`}>
                    <td><strong>{b.band}</strong></td>
                    <td>
                      {b.range ??
                        (b.min_score !== undefined && b.max_score !== undefined
                          ? `${b.min_score}–${b.max_score}`
                          : "—")}
                    </td>
                    <td className="muted">{b.description || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
};

function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("review");
  const [latestReview, setLatestReview] = useState<ReviewResponse | null>(null);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <a
            href="/"
            className="brand"
            onClick={(e) => {
              e.preventDefault();
              setActiveTab("review");
              setLatestReview(null);
              if (window.location.pathname !== "/") {
                window.history.pushState({}, "", "/");
              }
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            title="Go to Raly Home"
          >
            <img src="/logo.png" alt="Raly logo" className="brand-logo" />
            <div>
              <h1 className="brand-title">Raly</h1>
              <p className="brand-subtitle">Research Reviewed. Insights Revealed.</p>
            </div>
          </a>

          <nav className="nav-tabs" aria-label="Primary navigation">
            <button
              type="button"
              className={`nav-tab ${activeTab === "review" ? "active" : ""}`}
              onClick={() => setActiveTab("review")}
            >
              <i className="bi bi-file-earmark-check me-1" /> Upload &amp; Review
            </button>
            <button
              type="button"
              className={`nav-tab ${activeTab === "search" ? "active" : ""}`}
              onClick={() => setActiveTab("search")}
            >
              <i className="bi bi-search me-1" /> Semantic Search &amp; Corpus
            </button>
            <button
              type="button"
              className={`nav-tab ${activeTab === "authors" ? "active" : ""}`}
              onClick={() => setActiveTab("authors")}
            >
              <i className="bi bi-diagram-3 me-1" /> Author Graph
            </button>
            <button
              type="button"
              className={`nav-tab ${activeTab === "rubric" ? "active" : ""}`}
              onClick={() => setActiveTab("rubric")}
            >
              <i className="bi bi-list-check me-1" /> Scoring Rubric
            </button>
          </nav>
        </div>
      </header>

      <main className="main-content">
        {activeTab === "review" && (
          <>
            <PaperUploadPanel
              onReviewStart={() => setLatestReview(null)}
              onReviewComplete={(review) => setLatestReview(review)}
            />
            {latestReview && <ReviewReportView key={latestReview.review_id} review={latestReview} />}
          </>
        )}

        {activeTab === "search" && <PaperSearchPanel />}

        {activeTab === "authors" && <AuthorGraphPanel />}

        {activeTab === "rubric" && <RubricPanel />}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
