/**
 * TypeScript interfaces matching the Raly FastAPI backend schemas.
 */

export type DescriptiveBandLabel =
  | 'Excellent'
  | 'Good'
  | 'Needs improvement'
  | 'Weak'
  | 'Major concerns'
  | 'Not applicable'
  | string;

/**
 * Standardized 14-field review output for each questionnaire item.
 * Mirrors `QuestionReviewResponseSchema` in `apps/api/app/schemas/review.py`.
 */
export interface QuestionReviewResponse {
  paper_id: string;
  review_dimension: string;
  question_id: string;
  question_text: string;
  score: number | null;
  evidence_quote: string;
  page_number: number | null;
  section_name: string | null;
  supporting_source_dois: string[];
  recommendation: string;
  confidence: number;
  assessment_status: string;
  model_version: string;
  review_timestamp: string;
}

/**
 * Per-dimension breakdown inside `ReviewResponse.dimensions`.
 */
export interface DimensionBreakdown {
  label: string;
  score: number | null;
  band: DescriptiveBandLabel;
  raw_weight: number;
  percentage_weight: number;
  normalized_weight: number;
  weighted_contribution: number;
  applicable_questions: number;
  confidence: number;
  summary: string;
  metrics: Record<string, unknown>;
}

export interface ReviewFinding {
  dimension?: string;
  severity?: 'info' | 'low' | 'medium' | 'high' | 'critical' | string;
  message?: string;
  recommendation?: string;
  location?: string;
  [key: string]: unknown;
}

export interface SimilarityMatch {
  paper_id: string;
  chunk_id: string;
  score: number;
  page_number?: number | null;
  note?: string;
  [key: string]: unknown;
}

/**
 * Complete paper quality review response.
 * Mirrors `ReviewResponse` in `apps/api/app/schemas/review.py`.
 */
export interface LocalLLMOption {
  id: string;
  provider: string;
  model: string;
  label: string;
}

export interface DomainProfileOption {
  id: string;
  label: string;
  description: string;
  criteria: string[];
}

export interface DocumentTypeOption {
  id: string;
  label: string;
  description: string;
  expected_sections: string[];
  is_default?: boolean;
}

export interface DocumentTypeContext {
  selected_type: string;
  selected_label: string;
  effective_type: string;
  effective_label: string;
  detected_type: string;
  detected_label: string;
  detection_mode: string;
  confidence: number;
  matches_selected: boolean;
  matched_sections: string[];
  matched_expected_sections: string[];
  missing_sections: string[];
  type_signals: string[];
  all_scores: Record<string, number>;
}

export interface DomainContext {
  domain_id: string;
  domain_label: string;
  detection_mode: string;
  confidence: number;
  coverage_percent: number;
  matched_keywords: string[];
  manuscript_stats: {
    word_count: number;
    sentence_count: number;
    citation_markers: number;
    quantitative_values: number;
  };
}

export interface ReviewResponse {
  review_id: string;
  paper_id: string;
  status: string;
  rubric_version: string;
  overall_score: number | null;
  grade: DescriptiveBandLabel | null;
  suggested_decision?: string | null;
  editor_decision?: string | null;
  editor_notes?: string | null;
  calibration_disclaimer: string;
  document_type_context?: DocumentTypeContext | null;
  domain_context?: DomainContext | null;
  dimensions: Record<string, DimensionBreakdown>;
  question_responses: QuestionReviewResponse[];
  findings: ReviewFinding[];
  strengths: string[];
  weaknesses: string[];
  recommendations: string[];
  similarity_matches: SimilarityMatch[];
  total_pages: number;
  analyzed_pages: number;
  free_pages_used: number;
  billable_pages: number;
  billing_tier: 'free' | 'pay_as_you_go' | string;
}

export interface ReviewTextRequest {
  paper_id: string;
  text: string;
  total_pages?: number;
  paid_access?: boolean;
  check_similarity?: boolean;
  llm_model?: string;
  domain?: string;
  document_type?: string;
}

export interface DescriptiveBand {
  min_score: number;
  max_score: number;
  label: string;
}

export interface RubricDimensionInfo {
  label: string;
  suggested_weight: number;
  percentage_weight: number;
  normalized_weight: number;
}

/**
 * Active SaaS scoring rubric configuration.
 * Mirrors `/api/v1/reviews/rubric`.
 */
export interface RubricResponse {
  rubric_version: string;
  free_page_allowance: number;
  calibration_disclaimer: string;
  descriptive_bands: DescriptiveBand[];
  raw_weight_sum: number;
  dimensions: Record<string, RubricDimensionInfo>;
}

/**
 * Semantic search chunk match.
 * Mirrors `SearchMatchResponse` in `apps/api/app/schemas/paper.py`.
 */
export interface SearchMatchResponse {
  chunk_id: string;
  paper_id: string;
  chunk_index: number;
  content: string;
  score: number;
  page_number: number | null;
  section_name: string | null;
  metadata_json: Record<string, unknown>;
}

export interface SemanticSearchResponse {
  query: string;
  matches: SearchMatchResponse[];
}

/**
 * Paper metadata record.
 * Mirrors `PaperResponse` in `apps/api/app/schemas/paper.py`.
 */
export interface PaperResponse {
  paper_id: string;
  title: string;
  doi: string | null;
  arxiv_id: string | null;
  pmc_id: string | null;
  openalex_id: string | null;
  authors: string[];
  affiliations: string[];
  publication_year: number | null;
  published_date: string | null;
  venue: string | null;
  publisher: string | null;
  source: string | null;
  is_open_access: boolean;
  oa_status: string | null;
  license: string | null;
  pdf_url: string | null;
  pdf_uri: string | null;
  pdf_sha256: string | null;
  pdf_size_bytes: number | null;
  download_status: string;
  vector_status: string;
  abstract: string | null;
}

export interface IngestDOIResponse {
  paper: PaperResponse;
  indexed_chunks: number;
}
