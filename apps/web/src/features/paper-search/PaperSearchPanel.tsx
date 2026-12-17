import React, { useCallback, useEffect, useState } from "react";
import {
  type AdminCollectorStatus,
  type CollectBatchResponse,
  collectOpenAccessBatch,
  fetchCollectorStatus,
  ingestByDoi,
  listPapers,
  searchSemantic,
  startAdminCollector,
  stopAdminCollector,
} from "../../services/api";
import type {
  IngestDOIResponse,
  PaperResponse,
  PublisherFilter,
  SearchMatchResponse,
} from "../../types/raly";
import { downloadBibTeX, downloadRIS } from "../../utils/citations";

const PUBLISHERS: Array<{ value: PublisherFilter; label: string }> = [
  { value: "all", label: "All Publishers" },
  { value: "arxiv", label: "arXiv" },
  { value: "mdpi", label: "MDPI" },
  { value: "springer", label: "Springer" },
  { value: "acm", label: "ACM" },
  { value: "ieee", label: "IEEE" },
];

export const PaperSearchPanel: React.FC = () => {
  // Semantic search state
  const [query, setQuery] = useState("");
  const [publisher, setPublisher] = useState<PublisherFilter>("all");
  const [topK, setTopK] = useState(10);
  const [matches, setMatches] = useState<SearchMatchResponse[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  // DOI ingestion state
  const [doi, setDoi] = useState("");
  const [downloadPdf, setDownloadPdf] = useState(true);
  const [vectorize, setVectorize] = useState(true);
  const [ingestLoading, setIngestLoading] = useState(false);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [ingestResult, setIngestResult] = useState<IngestDOIResponse | null>(null);

  // Batch collector bot state
  const [botQuery, setBotQuery] = useState("machine learning");
  const [botTarget, setBotTarget] = useState(10);
  const [adminCollector, setAdminCollector] = useState<AdminCollectorStatus | null>(null);
  const [adminActionLoading, setAdminActionLoading] = useState(false);
  const [botLoading, setBotLoading] = useState(false);
  const [botError, setBotError] = useState<string | null>(null);
  const [botResult, setBotResult] = useState<CollectBatchResponse | null>(null);

  // Corpus table state
  const [papers, setPapers] = useState<PaperResponse[]>([]);
  const [totalPapers, setTotalPapers] = useState(0);
  const [papersLoading, setPapersLoading] = useState(false);
  const [papersError, setPapersError] = useState<string | null>(null);

  const loadCorpus = useCallback(async (pubFilter: PublisherFilter) => {
    setPapersLoading(true);
    setPapersError(null);
    try {
      const res = await listPapers(pubFilter);
      setPapers(res.items);
      setTotalPapers(res.total);
    } catch (err) {
      setPapersError(err instanceof Error ? err.message : "Failed to load corpus papers.");
    } finally {
      setPapersLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCorpus(publisher);
  }, [publisher, loadCorpus]);

  const handleSemanticSearch = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!query.trim()) {
      setSearchError("Enter a search query to run semantic vector retrieval.");
      return;
    }
    setSearchLoading(true);
    setSearchError(null);
    setHasSearched(true);
    try {
      const res = await searchSemantic(query.trim(), topK, publisher);
      setMatches(res.matches);
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "Semantic search failed.");
    } finally {
      setSearchLoading(false);
    }
  };

  const handleIngestDoi = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!doi.trim()) {
      setIngestError("Please enter a DOI (e.g. 10.1038/s41586-021-03819-2).");
      return;
    }
    setIngestLoading(true);
    setIngestError(null);
    setIngestResult(null);
    try {
      const res = await ingestByDoi(doi.trim(), downloadPdf, vectorize);
      setIngestResult(res);
      setDoi("");
      await loadCorpus(publisher);
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : "DOI ingestion failed.");
    } finally {
      setIngestLoading(false);
    }
  };

  const handleRunBot = async (event: React.FormEvent) => {
    event.preventDefault();
    setBotLoading(true);
    setBotError(null);
    setBotResult(null);
    try {
      const res = await collectOpenAccessBatch(botQuery, botTarget);
      setBotResult(res);
      await loadCorpus(publisher);
    } catch (err) {
      setBotError(err instanceof Error ? err.message : "Collector bot failed.");
    } finally {
      setBotLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const st = await fetchCollectorStatus();
        if (active) {
          setAdminCollector(st);
          if (st.running) {
            void loadCorpus(publisher);
          }
        }
      } catch {
        // ignore polling error
      }
    };
    void poll();
    const timer = window.setInterval(() => {
      if (adminCollector?.running) {
        void poll();
      }
    }, 3000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [adminCollector?.running, publisher]);

  const handleToggleAdminCollector = async () => {
    setAdminActionLoading(true);
    setBotError(null);
    try {
      const st = adminCollector?.running
        ? await stopAdminCollector()
        : await startAdminCollector(botQuery, Math.max(50, botTarget));
      setAdminCollector(st);
      await loadCorpus(publisher);
    } catch (err) {
      setBotError(err instanceof Error ? err.message : "Failed to toggle admin collector.");
    } finally {
      setAdminActionLoading(false);
    }
  };

  return (
    <div className="search-corpus-layout">
      {/* pgvector Semantic Search */}
      <section className="card">
        <div className="section-heading">
          <div>
            <h2>
              <i className="bi bi-search text-primary me-2" />
              pgvector Semantic Search
            </h2>
            <p className="muted">
              Search indexed manuscript chunks by meaning across open-access publishers.
            </p>
          </div>
        </div>

        <form onSubmit={handleSemanticSearch} className="search-bar-form">
          <input
            type="text"
            className="search-input"
            placeholder="e.g. transformer attention scaling laws, ablation study methodology..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select
            value={publisher}
            onChange={(e) => setPublisher(e.target.value as PublisherFilter)}
            aria-label="Filter by publisher"
          >
            {PUBLISHERS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            aria-label="Top K results"
          >
            <option value={5}>Top 5</option>
            <option value={10}>Top 10</option>
            <option value={20}>Top 20</option>
            <option value={50}>Top 50</option>
          </select>
          <button type="submit" className="btn btn-primary" disabled={searchLoading}>
            <i className="bi bi-search me-1" />
            {searchLoading ? "Searching..." : "Search Corpus"}
          </button>
        </form>

        {searchError && (
          <div className="alert alert-error" role="alert">
            {searchError}
          </div>
        )}

        {hasSearched && !searchLoading && !searchError && (
          <div className="search-results">
            <div className="results-meta muted small">
              Showing {matches.length} ranked chunk{matches.length === 1 ? "" : "s"}
            </div>
            {matches.length === 0 ? (
              <p className="muted">No matching chunks found in the indexed corpus.</p>
            ) : (
              <div className="chunk-results-list">
                {matches.map((match, index) => (
                  <article key={match.chunk_id} className="chunk-card">
                    <div className="chunk-header">
                      <div className="chunk-badges">
                        <span className="rank-badge">#{index + 1}</span>
                        <code>{match.paper_id}</code>
                        <span className="muted small">Chunk #{match.chunk_index}</span>
                        {match.page_number !== null && (
                          <span className="dim-pill">Page {match.page_number}</span>
                        )}
                        {match.section_name && (
                          <span className="dim-pill">{match.section_name}</span>
                        )}
                      </div>
                      <span className="score-pill">
                        Similarity: {(match.score * 100).toFixed(1)}%
                      </span>
                    </div>
                    <p className="chunk-content">{match.content}</p>
                  </article>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {/* DOI Ingestion Form */}
      <section className="card">
        <div className="section-heading">
          <div>
            <h2>Ingest Paper by DOI</h2>
            <p className="muted">
              Resolve metadata, download open-access PDFs, and vectorize chunks into pgvector.
            </p>
          </div>
        </div>

        <form onSubmit={handleIngestDoi} className="doi-form">
          <div className="doi-input-row">
            <input
              type="text"
              placeholder="Enter DOI (e.g. 10.48550/arXiv.1706.03762)"
              value={doi}
              onChange={(e) => setDoi(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={ingestLoading}>
              {ingestLoading ? "Ingesting..." : "Ingest DOI"}
            </button>
          </div>
          <div className="doi-options">
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={downloadPdf}
                onChange={(e) => setDownloadPdf(e.target.checked)}
              />
              <span>Download Open-Access PDF</span>
            </label>
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={vectorize}
                onChange={(e) => setVectorize(e.target.checked)}
              />
              <span>Vectorize into pgvector</span>
            </label>
          </div>
        </form>

        {ingestError && (
          <div className="alert alert-error" role="alert">
            {ingestError}
          </div>
        )}

        {ingestResult && (
          <div className="alert alert-success" role="status">
            <strong>Ingested:</strong> {ingestResult.paper.title} (
            <code>{ingestResult.paper.paper_id}</code>) · Indexed{" "}
            <strong>{ingestResult.indexed_chunks}</strong> chunks.
          </div>
        )}
      </section>

      {/* OA Collector Bot */}
      <section className="card">
        <div className="section-heading">
          <div>
            <h2>OA Collector Bot (Auto-Index to pgvector)</h2>
            <p className="muted">
              Continuous background collector is active in Docker; you can also trigger an on-demand batch across arXiv, MDPI, Springer, ACM &amp; IEEE.
            </p>
          </div>
        </div>
        <form onSubmit={handleRunBot} className="search-bar-form">
          <input
            type="text"
            className="search-input"
            value={botQuery}
            onChange={(e) => setBotQuery(e.target.value)}
            placeholder="Topic query (e.g. machine learning, clinical trials)"
          />
          <select
            value={botTarget}
            onChange={(e) => setBotTarget(Number(e.target.value))}
            aria-label="Target papers count"
          >
            <option value={5}>5 papers</option>
            <option value={10}>10 papers</option>
            <option value={25}>25 papers</option>
            <option value={50}>50 papers</option>
          </select>
          <button type="submit" className="btn btn-primary" disabled={botLoading}>
            {botLoading ? "Collecting & Indexing..." : "Run Collector Batch"}
          </button>
        </form>
        {botError && (
          <div className="alert alert-error" role="alert">
            {botError}
          </div>
        )}
        {botResult && (
          <div className="alert alert-success" role="status">
            <strong>Batch Complete:</strong> Collected <strong>{botResult.collected_count}</strong> papers, downloaded{" "}
            <strong>{botResult.downloaded_count}</strong> PDFs into <code>pgvector</code>.
          </div>
        )}
      </section>

      {/* Ingested Papers Table */}
      <section className="card">
        <div className="section-heading">
          <div>
            <h2>
              <i className="bi bi-database-check text-primary me-2" />
              Ingested Corpus ({totalPapers})
            </h2>
            <p className="muted">
              Papers registered in the Raly metadata and vector store
              {adminCollector?.running && (
                <span className="badge text-bg-warning ms-2">
                  <i className="bi bi-arrow-repeat me-1" />
                  Collecting ({adminCollector.query}): {adminCollector.collected_count}/{adminCollector.target_count} · +{adminCollector.new_papers} new
                  {adminCollector.stop_requested ? " (Stopping...)" : ""}
                </span>
              )}
              {!adminCollector?.running && adminCollector?.finished_at && (
                <span className="badge text-bg-success ms-2">
                  <i className="bi bi-check-circle me-1" />
                  Last run: +{adminCollector.new_papers} new (Total: {adminCollector.corpus_total})
                </span>
              )}
            </p>
          </div>
          <div className="corpus-actions d-flex align-items-center gap-2 flex-wrap">
            <button
              type="button"
              className={`btn btn-sm ${adminCollector?.running ? "btn-danger" : "btn-success"}`}
              onClick={() => void handleToggleAdminCollector()}
              disabled={adminActionLoading}
              title={adminCollector?.running ? "Stop Admin Corpus Collector" : "Start Admin Corpus Collector"}
            >
              <i className={`bi ${adminCollector?.running ? "bi-stop-fill" : "bi-play-fill"} me-1`} />
              {adminCollector?.running
                ? adminCollector.stop_requested
                  ? "Stopping..."
                  : "Stop Collect"
                : "Admin Collect"}
            </button>
            <select
              value={publisher}
              onChange={(e) => setPublisher(e.target.value as PublisherFilter)}
              aria-label="Filter corpus table by publisher"
            >
              {PUBLISHERS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => void loadCorpus(publisher)}
              disabled={papersLoading}
            >
              <i className="bi bi-arrow-clockwise me-1" />
              {papersLoading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        </div>

        {papersError && (
          <div className="alert alert-error" role="alert">
            {papersError}
          </div>
        )}

        {papersLoading && papers.length === 0 ? (
          <p className="muted">Loading corpus papers...</p>
        ) : papers.length === 0 ? (
          <p className="muted">No papers found for the selected publisher filter.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Title &amp; Authors</th>
                  <th>Publisher</th>
                  <th>Year</th>
                  <th>Identifiers</th>
                  <th>Download</th>
                  <th>Vector Index</th>
                  <th>Cite</th>
                </tr>
              </thead>
              <tbody>
                {papers.map((paper) => (
                  <tr key={paper.paper_id}>
                    <td>
                      <div className="paper-title-cell">
                        <strong>{paper.title}</strong>
                        {paper.authors.length > 0 && (
                          <span className="muted small">
                            {paper.authors.slice(0, 3).join(", ")}
                            {paper.authors.length > 3 ? " et al." : ""}
                          </span>
                        )}
                      </div>
                    </td>
                    <td>
                      <span className="dim-pill">{paper.publisher || paper.source || "—"}</span>
                    </td>
                    <td>{paper.publication_year ?? "—"}</td>
                    <td className="mono small">
                      {paper.doi ? <div>DOI: {paper.doi}</div> : null}
                      {paper.arxiv_id ? <div>arXiv: {paper.arxiv_id}</div> : null}
                      {!paper.doi && !paper.arxiv_id ? paper.paper_id : null}
                    </td>
                    <td>
                      <span className={`status-pill status-${paper.download_status}`}>
                        {paper.download_status}
                      </span>
                    </td>
                    <td>
                      <span className={`status-pill status-${paper.vector_status}`}>
                        {paper.vector_status}
                      </span>
                    </td>
                    <td>
                      <div className="btn-group btn-group-sm" role="group" aria-label="Export citation">
                        <button
                          type="button"
                          className="btn btn-outline-secondary"
                          title="Download BibTeX (.bib)"
                          onClick={() =>
                            downloadBibTeX(
                              [
                                {
                                  paper_id: paper.paper_id,
                                  title: paper.title,
                                  authors: paper.authors,
                                  year: paper.publication_year,
                                  venue: paper.venue,
                                  publisher: paper.publisher,
                                  doi: paper.doi,
                                  arxiv_id: paper.arxiv_id,
                                  url: paper.pdf_url,
                                },
                              ],
                              `${paper.paper_id.replace(/[^a-zA-Z0-9_-]/g, "_")}.bib`
                            )
                          }
                        >
                          .bib
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline-secondary"
                          title="Download RIS (.ris)"
                          onClick={() =>
                            downloadRIS(
                              [
                                {
                                  paper_id: paper.paper_id,
                                  title: paper.title,
                                  authors: paper.authors,
                                  year: paper.publication_year,
                                  venue: paper.venue,
                                  publisher: paper.publisher,
                                  doi: paper.doi,
                                  arxiv_id: paper.arxiv_id,
                                  url: paper.pdf_url,
                                },
                              ],
                              `${paper.paper_id.replace(/[^a-zA-Z0-9_-]/g, "_")}.ris`
                            )
                          }
                        >
                          .ris
                        </button>
                      </div>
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
