export type AssessmentBand =
  | "Excellent"
  | "Good"
  | "Needs improvement"
  | "Weak"
  | "Major concerns"
  | "Not applicable";

export type PublisherFilter = "all" | "arxiv" | "mdpi" | "springer" | "acm" | "ieee";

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

export interface DimensionBreakdown {
  label: string;
  score: number | null;
  band: string;
  raw_weight: number;
  percentage_weight: number;
  normalized_weight: number;
  weighted_contribution: number;
  applicable_questions: number;
  confidence: number;
  summary: string;
  metrics: Record<string, unknown>;
}

export interface SimilarityMatch {
  paper_id: string;
  title?: string | null;
  url?: string | null;
  chunk_id: string;
  score: number;
  page_number: number | null;
  note?: string;
}

export type EditorDecisionType =
  | "accept"
  | "minor_revision"
  | "major_revision"
  | "reject";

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
  criteria_met: Array<{
    id: string;
    label: string;
    matched_term: string;
    evidence: string;
  }>;
  criteria_missing: Array<{
    id: string;
    label: string;
    severity: string;
    recommendation: string;
  }>;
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
  grade: string | null;
  suggested_decision?: EditorDecisionType | null;
  editor_decision?: EditorDecisionType | null;
  editor_notes?: string | null;
  decided_at?: string | null;
  email_notification?: {
    status: string;
    provider: string;
    to: string;
    subject: string;
  } | null;
  calibration_disclaimer: string;
  document_type_context?: DocumentTypeContext | null;
  domain_context?: DomainContext | null;
  dimensions: Record<string, DimensionBreakdown>;
  question_responses: QuestionReviewResponse[];
  findings: Record<string, unknown>[];
  strengths: string[];
  weaknesses: string[];
  recommendations: string[];
  similarity_matches: SimilarityMatch[];
  total_pages: number;
  analyzed_pages: number;
  free_pages_used: number;
  billable_pages: number;
  billing_tier: string;
}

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

export interface PaperListResponse {
  total: number;
  items: PaperResponse[];
}

export interface IngestDOIResponse {
  paper: PaperResponse;
  indexed_chunks: number;
}

export interface AuthorPaperSummary {
  paper_id: string;
  title: string;
  year: number | null;
  venue?: string | null;
  publisher?: string | null;
  url: string;
}

export interface AuthorGraphNode {
  id: string;
  label: string;
  paper_count: number;
  is_query_match: boolean;
  hop: number;
  affiliations: string[];
  years: number[];
  papers: AuthorPaperSummary[];
}

export interface AuthorGraphEdge {
  source: string;
  target: string;
  weight: number;
  shared_papers: AuthorPaperSummary[];
}

export interface AuthorGraphResponse {
  query: string;
  depth: number;
  matched_authors: string[];
  available_authors: Array<{ name: string; paper_count: number }>;
  nodes: AuthorGraphNode[];
  edges: AuthorGraphEdge[];
  stats: {
    total_nodes: number;
    total_edges: number;
    matched_papers: number;
  };
}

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

export interface LocalLLMOption {
  id: string;
  provider: string;
  model: string;
  label: string;
}

export interface DescriptiveBandInfo {
  band: string;
  min_score?: number;
  max_score?: number;
  range?: string;
  description?: string;
}

export interface RubricDimensionInfo {
  label: string;
  suggested_weight: number;
  percentage_weight: number;
  normalized_weight: number;
}

export interface RubricResponse {
  rubric_version: string;
  free_page_allowance: number;
  calibration_disclaimer: string;
  descriptive_bands: DescriptiveBandInfo[];
  raw_weight_sum: number;
  dimensions: Record<string, RubricDimensionInfo>;
}
