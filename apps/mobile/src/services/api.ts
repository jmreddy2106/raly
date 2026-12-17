import { Platform } from 'react-native';

import {
  DocumentTypeOption,
  DomainProfileOption,
  IngestDOIResponse,
  LocalLLMOption,
  ReviewResponse,
  ReviewTextRequest,
  RubricResponse,
  SemanticSearchResponse,
} from '../types/raly';

export const DEFAULT_API_BASE_URL = 'http://localhost:8000';
export const ANDROID_EMULATOR_API_URL = 'http://10.0.2.2:8000';

let configuredBaseUrl: string =
  process.env.EXPO_PUBLIC_RALY_API_URL?.trim() || DEFAULT_API_BASE_URL;

/**
 * Normalize a base URL by trimming whitespace and trailing slashes.
 */
export function normalizeBaseUrl(url: string): string {
  return url.trim().replace(/\/+$/, '');
}

/**
 * Returns the current API base URL.
 */
export function getApiBaseUrl(): string {
  return configuredBaseUrl;
}

/**
 * Updates the active API base URL (e.g., to `http://10.0.2.2:8000` or a custom LAN IP).
 */
export function setApiBaseUrl(url: string): string {
  const normalized = normalizeBaseUrl(url);
  configuredBaseUrl = normalized || DEFAULT_API_BASE_URL;
  return configuredBaseUrl;
}

/**
 * Returns a platform-aware preset URL:
 * - Android emulator uses `http://10.0.2.2:8000` to reach host localhost
 * - iOS simulator / web uses `http://localhost:8000`
 * - Custom LAN IP (if provided) returns `http://<lanIp>:<port>`
 */
export function resolveApiBaseUrl(customLanIp?: string, port = 8000): string {
  if (customLanIp && customLanIp.trim().length > 0) {
    const cleaned = customLanIp.trim().replace(/^https?:\/\//, '').replace(/\/+$/, '');
    const hostPort = cleaned.includes(':') ? cleaned : `${cleaned}:${port}`;
    return `http://${hostPort}`;
  }
  if (Platform.OS === 'android') {
    return ANDROID_EMULATOR_API_URL;
  }
  return DEFAULT_API_BASE_URL;
}

export class RalyApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'RalyApiError';
    this.status = status;
    this.detail = detail;
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  const fallback = `Request failed with status ${response.status}`;
  try {
    const body = await response.json();
    if (typeof body?.detail === 'string') {
      return body.detail;
    }
    if (Array.isArray(body?.detail)) {
      return body.detail
        .map((item: { msg?: string }) => item?.msg || JSON.stringify(item))
        .join('; ');
    }
    return fallback;
  } catch {
    try {
      const text = await response.text();
      return text || fallback;
    } catch {
      return fallback;
    }
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${configuredBaseUrl}${path}`;
  const response = await fetch(url, init);
  if (!response.ok) {
    const detail = await parseErrorDetail(response);
    throw new RalyApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

/**
 * Fetch the active SaaS scoring rubric, dimension weights, and descriptive bands.
 */
export async function fetchRubric(): Promise<RubricResponse> {
  return requestJson<RubricResponse>('/api/v1/reviews/rubric');
}

export async function fetchLocalLlmModels(): Promise<{
  models: LocalLLMOption[];
}> {
  return requestJson<{ models: LocalLLMOption[] }>(
    '/api/v1/reviews/llm-models',
  );
}

export async function fetchReviewDomains(): Promise<{
  domains: DomainProfileOption[];
}> {
  return requestJson<{ domains: DomainProfileOption[] }>(
    '/api/v1/reviews/domains',
  );
}

export async function fetchDocumentTypes(): Promise<{
  document_types: DocumentTypeOption[];
}> {
  return requestJson<{ document_types: DocumentTypeOption[] }>(
    '/api/v1/reviews/document-types',
  );
}

export function getReviewPdfDownloadUrl(reviewId: string): string {
  return `${configuredBaseUrl}/api/v1/reviews/${encodeURIComponent(reviewId)}/report.pdf`;
}

/**
 * Upload a manuscript document for full-paper quality review on the server.
 */
export async function uploadDocumentForReview(
  fileUri: string,
  fileName: string,
  mimeType: string,
  paperId = 'uploaded-paper',
  paidAccess = true,
  checkSimilarity = true,
  llmModel = 'heuristic:default',
  domain = 'auto',
  documentType = 'research_paper',
): Promise<ReviewResponse> {
  const formData = new FormData();

  formData.append('file', {
    uri: fileUri,
    name: fileName || 'manuscript.pdf',
    type: mimeType || 'application/pdf',
  } as unknown as Blob);

  formData.append('paper_id', (paperId.trim() || 'uploaded-paper').slice(0, 30));
  formData.append('paid_access', String(paidAccess));
  formData.append('check_similarity', String(checkSimilarity));
  formData.append('llm_model', llmModel);
  formData.append('domain', domain);
  formData.append('document_type', documentType);

  return requestJson<ReviewResponse>('/api/v1/reviews/analyze-document', {
    method: 'POST',
    body: formData,
    headers: {
      Accept: 'application/json',
    },
  });
}

/**
 * Analyze raw manuscript text directly across all 6 dimensions and 1-5 questionnaire.
 */
export async function analyzeTextForReview(
  payload: ReviewTextRequest,
): Promise<ReviewResponse> {
  return requestJson<ReviewResponse>('/api/v1/reviews/analyze-text', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({
      paper_id: (payload.paper_id.trim() || 'text-draft').slice(0, 30),
      text: payload.text,
      total_pages: payload.total_pages ?? 1,
      paid_access: payload.paid_access ?? true,
      check_similarity: payload.check_similarity ?? true,
      llm_model: payload.llm_model ?? 'heuristic:default',
      domain: payload.domain ?? 'auto',
      document_type: payload.document_type ?? 'research_paper',
    }),
  });
}

/**
 * Run pgvector semantic search across indexed papers.
 */
export async function searchSemantic(
  query: string,
  topK = 10,
): Promise<SemanticSearchResponse> {
  return requestJson<SemanticSearchResponse>('/api/v1/search/semantic', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({
      query: query.trim(),
      top_k: topK,
    }),
  });
}

/**
 * Ingest an open-access paper by DOI, download its PDF, and index chunks into pgvector.
 */
export async function ingestByDoi(
  doi: string,
  downloadPdf = true,
  vectorize = true,
): Promise<IngestDOIResponse> {
  return requestJson<IngestDOIResponse>('/api/v1/papers/ingest/doi', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({
      doi: doi.trim(),
      download_pdf: downloadPdf,
      vectorize,
    }),
  });
}
