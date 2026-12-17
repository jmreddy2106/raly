import type {
  AuthorGraphResponse,
  DocumentTypeOption,
  DomainProfileOption,
  EditorDecisionType,
  IngestDOIResponse,
  LocalLLMOption,
  PaperListResponse,
  ReviewResponse,
  RubricResponse,
  SemanticSearchResponse,
} from "../types/raly";

export const API_BASE_URL =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, "") ||
  "http://localhost:8000";

export function resolveSimilarityMatchUrl(paperId: string, url?: string | null): string {
  if (url) {
    return url.startsWith("/") ? `${API_BASE_URL}${url}` : url;
  }
  const lower = paperId.toLowerCase();
  if (lower.startsWith("doi:")) {
    return `https://doi.org/${paperId.slice(4)}`;
  }
  if (lower.startsWith("arxiv:")) {
    return `https://arxiv.org/abs/${paperId.slice(6)}`;
  }
  return `${API_BASE_URL}/api/v1/papers/${encodeURIComponent(paperId)}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const data = (await response.json()) as { detail?: string | Array<{ msg?: string }> };
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        message = data.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
      }
    } catch {
      const text = await response.text().catch(() => "");
      if (text) {
        message = text;
      }
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export async function fetchRubric(): Promise<RubricResponse> {
  return requestJson<RubricResponse>("/api/v1/reviews/rubric");
}

export async function fetchLocalLlmModels(): Promise<{ models: LocalLLMOption[] }> {
  return requestJson<{ models: LocalLLMOption[] }>("/api/v1/reviews/llm-models");
}

export async function fetchReviewDomains(): Promise<{ domains: DomainProfileOption[] }> {
  return requestJson<{ domains: DomainProfileOption[] }>("/api/v1/reviews/domains");
}

export async function fetchDocumentTypes(): Promise<{ document_types: DocumentTypeOption[] }> {
  return requestJson<{ document_types: DocumentTypeOption[] }>("/api/v1/reviews/document-types");
}

export async function uploadDocumentForReview(
  file: File,
  paperId: string,
  paidAccess: boolean,
  checkSimilarity: boolean,
  llmModel: string = "heuristic:default",
  domain: string = "auto",
  documentType: string = "research_paper"
): Promise<ReviewResponse> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("paper_id", paperId.trim() || "uploaded-paper");
  formData.append("paid_access", String(paidAccess));
  formData.append("check_similarity", String(checkSimilarity));
  formData.append("llm_model", llmModel);
  formData.append("domain", domain);
  formData.append("document_type", documentType);

  return requestJson<ReviewResponse>("/api/v1/reviews/analyze-document", {
    method: "POST",
    body: formData,
  });
}

export async function analyzeTextForReview(
  paperId: string,
  text: string,
  totalPages: number,
  paidAccess: boolean,
  checkSimilarity: boolean,
  llmModel: string = "heuristic:default",
  domain: string = "auto",
  documentType: string = "research_paper"
): Promise<ReviewResponse> {
  return requestJson<ReviewResponse>("/api/v1/reviews/analyze-text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      paper_id: paperId.trim() || "pasted-manuscript",
      text,
      total_pages: Math.max(1, Math.floor(totalPages || 1)),
      paid_access: paidAccess,
      check_similarity: checkSimilarity,
      llm_model: llmModel,
      domain,
      document_type: documentType,
    }),
  });
}

export function getReviewPdfDownloadUrl(reviewId: string): string {
  return `${API_BASE_URL}/api/v1/reviews/${encodeURIComponent(reviewId)}/report.pdf`;
}

export async function submitEditorDecision(
  reviewId: string,
  decision: EditorDecisionType,
  notes?: string,
  authorEmail?: string
): Promise<ReviewResponse> {
  return requestJson<ReviewResponse>(`/api/v1/reviews/${encodeURIComponent(reviewId)}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      decision,
      notes: notes || null,
      author_email: authorEmail || null,
      send_email: Boolean(authorEmail),
    }),
  });
}

export async function searchSemantic(
  query: string,
  topK = 10,
  publisher?: string
): Promise<SemanticSearchResponse> {
  return requestJson<SemanticSearchResponse>("/api/v1/search/semantic", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      top_k: topK,
      publisher: publisher && publisher !== "all" ? publisher : null,
    }),
  });
}

export async function listPapers(publisher?: string): Promise<PaperListResponse> {
  const params = new URLSearchParams();
  if (publisher && publisher !== "all") {
    params.set("publisher", publisher);
  }
  const qs = params.toString();
  return requestJson<PaperListResponse>(`/api/v1/papers${qs ? `?${qs}` : ""}`);
}

export async function fetchAuthorGraph(
  query: string,
  depth: 1 | 2 = 1
): Promise<AuthorGraphResponse> {
  const qs = new URLSearchParams({
    q: query.trim(),
    depth: String(depth),
    max_nodes: "45",
  });
  return requestJson<AuthorGraphResponse>(`/api/v1/authors/graph?${qs.toString()}`);
}

export async function ingestByDoi(
  doi: string,
  downloadPdf = true,
  vectorize = true
): Promise<IngestDOIResponse> {
  return requestJson<IngestDOIResponse>("/api/v1/papers/ingest/doi", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      doi: doi.trim(),
      download_pdf: downloadPdf,
      vectorize,
    }),
  });
}

export interface CollectBatchResponse {
  job_id: string;
  target_count: number;
  collected_count: number;
  downloaded_count: number;
  skipped_count: number;
  failed_count: number;
  per_publisher: Record<string, number>;
}

export async function collectOpenAccessBatch(
  query: string,
  targetCount = 10,
  publishers: string[] = ["arxiv", "mdpi", "springer", "acm", "ieee"],
  downloadPdfs = true,
  vectorize = true
): Promise<CollectBatchResponse> {
  return requestJson<CollectBatchResponse>("/api/v1/papers/collect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: query.trim() || "machine learning",
      target_count: targetCount,
      publishers,
      download_pdfs: downloadPdfs,
      vectorize,
    }),
  });
}

export interface AdminCollectorStatus {
  running: boolean;
  stop_requested: boolean;
  started_at: string | null;
  finished_at: string | null;
  query: string;
  target_count: number;
  collected_count: number;
  new_papers: number;
  corpus_total: number;
  downloaded_count: number;
  failed_count: number;
  last_error: string | null;
}

export async function fetchCollectorStatus(): Promise<AdminCollectorStatus> {
  return requestJson<AdminCollectorStatus>("/api/v1/papers/collect/status");
}

export async function startAdminCollector(
  query: string,
  targetCount = 25,
  publishers: string[] = ["arxiv", "mdpi", "springer", "acm", "ieee"]
): Promise<AdminCollectorStatus> {
  return requestJson<AdminCollectorStatus>("/api/v1/papers/collect/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: query.trim() || "machine learning",
      target_count: targetCount,
      publishers,
      download_pdfs: true,
      vectorize: true,
    }),
  });
}

export async function stopAdminCollector(): Promise<AdminCollectorStatus> {
  return requestJson<AdminCollectorStatus>("/api/v1/papers/collect/stop", {
    method: "POST",
  });
}
