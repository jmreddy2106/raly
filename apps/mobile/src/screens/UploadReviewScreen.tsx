import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Linking,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { Ionicons } from '@expo/vector-icons';

import {
  analyzeTextForReview,
  fetchDocumentTypes,
  fetchLocalLlmModels,
  fetchReviewDomains,
  getReviewPdfDownloadUrl,
  uploadDocumentForReview,
} from '../services/api';
import {
  DimensionBreakdown,
  DocumentTypeOption,
  DomainProfileOption,
  LocalLLMOption,
  QuestionReviewResponse,
  ReviewResponse,
} from '../types/raly';
import { COLORS, getBandStyle } from '../theme';

const MAX_PAPER_ID_LEN = 30;

function sanitizePaperId(raw: string): string {
  return raw
    .replace(/\.[^/.]+$/, '')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9-_]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, MAX_PAPER_ID_LEN) || 'uploaded-paper';
}

const RESEARCH_SECTION_CHECKS: RegExp[] = [
  /\babstract\b/i,
  /\bintroduction\b/i,
  /\b(related work|literature review|literature survey|literature|background)\b/i,
  /\b(methodology|methods|materials and methods|proposed method|approach|architecture)\b/i,
  /\b(results and discussions?|results|experiments|evaluation|experimental setup)\b/i,
  /\b(conclusion|conclusions|future work)\b/i,
  /\b(references|bibliography|works cited)\b/i,
];

function isValidManuscriptText(text: string, documentType: string): boolean {
  const cleaned = text.trim();
  if (!cleaned) return false;
  const matched = RESEARCH_SECTION_CHECKS.filter((re) => re.test(cleaned));
  if (documentType === 'thesis' && /\b(thesis|dissertation|chapter\s+\d+)\b/i.test(cleaned)) {
    return matched.length >= 1;
  }
  return matched.length >= 2;
}

const ACCEPTED_EXTENSIONS = [
  '.pdf',
  '.md',
  '.txt',
  '.doc',
  '.docx',
  '.rtf',
  '.tex',
  '.html',
];

const PICKER_MIME_TYPES = [
  'application/pdf',
  'text/markdown',
  'text/plain',
  'application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'application/rtf',
  'text/rtf',
  'application/x-tex',
  'text/x-tex',
  'text/html',
];

type InputMode = 'document' | 'text';

interface PickedFile {
  uri: string;
  name: string;
  mimeType: string;
  size?: number;
}

export function UploadReviewScreen() {
  const [mode, setMode] = useState<InputMode>('document');
  const [paperId, setPaperId] = useState('uploaded-paper');
  const [paidAccess] = useState(true);
  const [pickedFile, setPickedFile] = useState<PickedFile | null>(null);

  const [manuscriptText, setManuscriptText] = useState('');
  const [totalPagesInput, setTotalPagesInput] = useState('4');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<ReviewResponse | null>(null);
  const [showAllQuestions, setShowAllQuestions] = useState(true);
  const [llmModels, setLlmModels] = useState<LocalLLMOption[]>([
    {
      id: 'heuristic:default',
      provider: 'heuristic',
      model: 'default',
      label: 'Fast Domain Heuristic (Instant)',
    },
  ]);
  const [selectedLlm, setSelectedLlm] = useState<string>('heuristic:default');
  const [domains, setDomains] = useState<DomainProfileOption[]>([
    {
      id: 'auto',
      label: 'Auto-Detect',
      description: 'Infer research field automatically',
      criteria: [],
    },
  ]);
  const [selectedDomain, setSelectedDomain] = useState<string>('auto');
  const [documentTypes, setDocumentTypes] = useState<DocumentTypeOption[]>([
    {
      id: 'research_paper',
      label: 'Research Paper',
      description: 'Default empirical/theoretical research manuscript',
      expected_sections: [],
      is_default: true,
    },
    {
      id: 'term_paper',
      label: 'Term Paper',
      description: 'Course paper or analytical essay',
      expected_sections: [],
    },
    {
      id: 'thesis',
      label: 'Thesis / Dissertation',
      description: 'Multi-chapter degree manuscript',
      expected_sections: [],
    },
    {
      id: 'survey_review',
      label: 'Survey / Review',
      description: 'Literature survey or systematic review',
      expected_sections: [],
    },
    {
      id: 'technical_report',
      label: 'Technical Report',
      description: 'Engineering or whitepaper report',
      expected_sections: [],
    },
    {
      id: 'auto',
      label: 'Auto-Detect',
      description: 'Infer manuscript type automatically',
      expected_sections: [],
    },
  ]);
  const [selectedDocumentType, setSelectedDocumentType] =
    useState<string>('research_paper');
  const [loadingModels, setLoadingModels] = useState(false);

  const loadModels = async () => {
    setLoadingModels(true);
    try {
      const [res, domainRes, docTypeRes] = await Promise.all([
        fetchLocalLlmModels(),
        fetchReviewDomains().catch(() => ({ domains: [] })),
        fetchDocumentTypes().catch(() => ({ document_types: [] })),
      ]);
      if (res.models.length > 0) {
        setLlmModels(res.models);
      }
      if (domainRes.domains.length > 0) {
        setDomains(domainRes.domains);
      }
      if (docTypeRes.document_types.length > 0) {
        setDocumentTypes(docTypeRes.document_types);
      }
    } catch {
      // Keep default heuristic option if server unreachable
    } finally {
      setLoadingModels(false);
    }
  };

  useEffect(() => {
    void loadModels();
  }, []);

  const handlePickDocument = async () => {
    setError(null);
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: PICKER_MIME_TYPES,
        copyToCacheDirectory: true,
        multiple: false,
      });

      if (result.canceled || !result.assets || result.assets.length === 0) {
        return;
      }

      const asset = result.assets[0];
      const lowerName = (asset.name || '').toLowerCase();
      const hasValidExt = ACCEPTED_EXTENSIONS.some((ext) =>
        lowerName.endsWith(ext),
      );
      if (!hasValidExt) {
        setError(
          `Unsupported file extension. Accepted: ${ACCEPTED_EXTENSIONS.join(', ')}`,
        );
        return;
      }

      setPickedFile({
        uri: asset.uri,
        name: asset.name,
        mimeType: asset.mimeType || 'application/pdf',
        size: asset.size,
      });
      setPaperId(sanitizePaperId(asset.name || 'uploaded-paper'));
      setReport(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to open document picker.',
      );
    }
  };

  const handleRunReview = async () => {
    setError(null);
    if (!selectedLlm) {
      setError('Please select a Server LLM model before running the review.');
      return;
    }
    setReport(null);
    setLoading(true);
    try {
      let response: ReviewResponse;
      if (mode === 'document') {
        if (!pickedFile) {
          setError('Please select a manuscript file first.');
          setLoading(false);
          return;
        }
        response = await uploadDocumentForReview(
          pickedFile.uri,
          pickedFile.name,
          pickedFile.mimeType,
          paperId.slice(0, MAX_PAPER_ID_LEN),
          paidAccess,
          true,
          selectedLlm,
          selectedDomain,
          selectedDocumentType,
        );
      } else {
        if (!manuscriptText.trim()) {
          setError('Please enter manuscript text to analyze.');
          setLoading(false);
          return;
        }
        if (!isValidManuscriptText(manuscriptText, selectedDocumentType)) {
          setError(
            'Review Error: Uploaded document does not match expected academic structure (missing sections such as Abstract, Introduction, Literature/Related Work, Methodology, Results & Discussions, or References).',
          );
          setLoading(false);
          return;
        }
        const parsedPages = Math.max(1, parseInt(totalPagesInput, 10) || 1);
        response = await analyzeTextForReview({
          paper_id: (paperId || 'text-draft').slice(0, MAX_PAPER_ID_LEN),
          text: manuscriptText,
          total_pages: parsedPages,
          paid_access: paidAccess,
          llm_model: selectedLlm,
          domain: selectedDomain,
          document_type: selectedDocumentType,
        });
      }
      setReport(response);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Review request failed.';
      setError(msg.startsWith('Review Error:') ? msg : `Review Error: ${msg}`);
    } finally {
      setLoading(false);
    }
  };

  const overallBandStyle = getBandStyle(report?.grade);

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Manuscript Input</Text>

        {/* Mode Switcher */}
        <View style={styles.modeRow}>
          <TouchableOpacity
            style={[
              styles.modeButton,
              mode === 'document' && styles.modeButtonActive,
            ]}
            onPress={() => setMode('document')}
          >
            <Ionicons
              name="document-attach-outline"
              size={16}
              color={mode === 'document' ? COLORS.card : COLORS.textSecondary}
            />
            <Text
              style={[
                styles.modeButtonText,
                mode === 'document' && styles.modeButtonTextActive,
              ]}
            >
              Upload File
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[
              styles.modeButton,
              mode === 'text' && styles.modeButtonActive,
            ]}
            onPress={() => setMode('text')}
          >
            <Ionicons
              name="create-outline"
              size={16}
              color={mode === 'text' ? COLORS.card : COLORS.textSecondary}
            />
            <Text
              style={[
                styles.modeButtonText,
                mode === 'text' && styles.modeButtonTextActive,
              ]}
            >
              Paste Text
            </Text>
          </TouchableOpacity>
        </View>

        <View style={styles.labelRow}>
          <Text style={styles.label}>Paper Identifier</Text>
          <Text style={styles.charCount}>
            {paperId.length}/{MAX_PAPER_ID_LEN} chars
          </Text>
        </View>
        <TextInput
          style={styles.input}
          value={paperId}
          onChangeText={(val) => setPaperId(val.slice(0, MAX_PAPER_ID_LEN))}
          maxLength={MAX_PAPER_ID_LEN}
          placeholder="e.g. uploaded-paper (max 30 chars)"
          placeholderTextColor={COLORS.textMuted}
          autoCapitalize="none"
        />

        <View style={styles.labelRow}>
          <Text style={styles.label}>Document Type (Default: Research Paper)</Text>
        </View>
        <View style={styles.llmRow}>
          {documentTypes.map((dt) => {
            const active = selectedDocumentType === dt.id;
            return (
              <TouchableOpacity
                key={dt.id}
                style={[styles.llmChip, active && styles.llmChipActive]}
                onPress={() => setSelectedDocumentType(dt.id)}
              >
                <Text
                  style={[
                    styles.llmChipText,
                    active && styles.llmChipTextActive,
                  ]}
                  numberOfLines={1}
                >
                  {dt.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>

        <View style={styles.labelRow}>
          <Text style={styles.label}>Research Domain</Text>
        </View>
        <View style={styles.llmRow}>
          {domains.map((dom) => {
            const active = selectedDomain === dom.id;
            return (
              <TouchableOpacity
                key={dom.id}
                style={[styles.llmChip, active && styles.llmChipActive]}
                onPress={() => setSelectedDomain(dom.id)}
              >
                <Text
                  style={[
                    styles.llmChipText,
                    active && styles.llmChipTextActive,
                  ]}
                  numberOfLines={1}
                >
                  {dom.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>

        <View style={styles.labelRow}>
          <Text style={styles.label}>Review Engine (Server)</Text>
          <TouchableOpacity onPress={loadModels} disabled={loadingModels}>
            <Text style={styles.refreshLink}>
              {loadingModels ? 'Loading...' : 'Refresh'}
            </Text>
          </TouchableOpacity>
        </View>
        <View style={styles.llmRow}>
          {llmModels.map((opt) => {
            const active = selectedLlm === opt.id;
            return (
              <TouchableOpacity
                key={opt.id}
                style={[styles.llmChip, active && styles.llmChipActive]}
                onPress={() => setSelectedLlm(opt.id)}
              >
                <Text
                  style={[
                    styles.llmChipText,
                    active && styles.llmChipTextActive,
                  ]}
                  numberOfLines={1}
                >
                  {opt.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>

        {mode === 'document' ? (
          <View style={styles.pickerBox}>
            <TouchableOpacity
              style={styles.pickButton}
              onPress={handlePickDocument}
            >
              <Ionicons
                name="cloud-upload-outline"
                size={20}
                color={COLORS.primary}
              />
              <Text style={styles.pickButtonText}>
                {pickedFile ? 'Change Document' : 'Select Manuscript File'}
              </Text>
            </TouchableOpacity>
            <Text style={styles.helperText}>
              Accepted: {ACCEPTED_EXTENSIONS.join(', ')}
            </Text>
            {pickedFile && (
              <View style={styles.fileChip}>
                <Ionicons
                  name="document-text-outline"
                  size={16}
                  color={COLORS.primary}
                />
                <Text style={styles.fileChipText} numberOfLines={1}>
                  {pickedFile.name}
                  {pickedFile.size
                    ? ` (${Math.max(1, Math.round(pickedFile.size / 1024))} KB)`
                    : ''}
                </Text>
              </View>
            )}
          </View>
        ) : (
          <View>
            <Text style={styles.label}>Estimated Total Pages</Text>
            <TextInput
              style={styles.input}
              value={totalPagesInput}
              onChangeText={setTotalPagesInput}
              keyboardType="number-pad"
              placeholder="1"
              placeholderTextColor={COLORS.textMuted}
            />
            <Text style={styles.label}>Manuscript Text</Text>
            <TextInput
              style={[styles.input, styles.textArea]}
              value={manuscriptText}
              onChangeText={setManuscriptText}
              placeholder="Paste abstract, methodology, results, or full manuscript text..."
              placeholderTextColor={COLORS.textMuted}
              multiline
              textAlignVertical="top"
            />
          </View>
        )}

        {/* Full-paper analysis enabled */}
        <View style={styles.switchRow}>
          <View style={styles.switchTextWrap}>
            <Text style={styles.switchLabel}>Full-Paper Scan Enabled</Text>
            <Text style={styles.helperText}>
              All pages of the manuscript are scanned and reviewed.
            </Text>
          </View>
        </View>

        {error && (
          <View style={styles.errorBox}>
            <Ionicons name="alert-circle" size={18} color={COLORS.danger} />
            <Text style={styles.errorText}>{error}</Text>
          </View>
        )}

        <TouchableOpacity
          style={[styles.submitButton, loading && styles.submitButtonDisabled]}
          onPress={handleRunReview}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator color={COLORS.card} />
          ) : (
            <>
              <Ionicons name="sparkles-outline" size={18} color={COLORS.card} />
              <Text style={styles.submitButtonText}>Run Quality Review</Text>
            </>
          )}
        </TouchableOpacity>
      </View>

      {/* Review Report */}
      {report && (
        <View style={styles.reportSection}>
          {/* Overall Score Card */}
          <View style={styles.card}>
            <View style={styles.scoreHeader}>
              <View>
                <Text style={styles.caption}>OVERALL QUALITY SCORE</Text>
                <Text style={styles.overallScore}>
                  {report.overall_score !== null
                    ? report.overall_score.toFixed(1)
                    : 'N/A'}
                  <Text style={styles.scoreOutOf}> / 100</Text>
                </Text>
              </View>
              <View
                style={[
                  styles.bandBadge,
                  { backgroundColor: overallBandStyle.bg },
                ]}
              >
                <Text
                  style={[styles.bandBadgeText, { color: overallBandStyle.text }]}
                >
                  {report.grade || 'N/A'}
                </Text>
              </View>
            </View>
            <Text style={styles.metaLine}>
              Review ID: {report.review_id} • Rubric {report.rubric_version}
            </Text>
          </View>

          {/* Calibration Disclaimer */}
          <View style={styles.disclaimerBox}>
            <Ionicons
              name="information-circle-outline"
              size={18}
              color={COLORS.warning}
            />
            <Text style={styles.disclaimerText}>
              {report.calibration_disclaimer}
            </Text>
          </View>

          {/* Document Type Classification */}
          {report.document_type_context && (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>
                Manuscript Type: {report.document_type_context.effective_label}
              </Text>
              <Text style={styles.metaLine}>
                Mode: {report.document_type_context.detection_mode} · Detected:{' '}
                {report.document_type_context.detected_label} (
                {Math.round(report.document_type_context.confidence * 100)}%)
              </Text>
              <Text style={styles.metaLine}>
                Sections:{' '}
                {report.document_type_context.matched_sections.join(', ') || 'none'}
              </Text>
            </View>
          )}

          {/* Domain Context */}
          {report.domain_context && (
            <View style={styles.card}>
              <Text style={styles.sectionTitle}>
                Domain: {report.domain_context.domain_label}
              </Text>
              <Text style={styles.metaLine}>
                Mode: {report.domain_context.detection_mode} · Confidence:{' '}
                {Math.round(report.domain_context.confidence * 100)}% · Criteria Coverage:{' '}
                {report.domain_context.coverage_percent}%
              </Text>
              <Text style={styles.metaLine}>
                {report.domain_context.manuscript_stats.word_count} words ·{' '}
                {report.domain_context.manuscript_stats.citation_markers} citations ·{' '}
                {report.domain_context.manuscript_stats.quantitative_values} quant metrics
              </Text>
            </View>
          )}

          {/* Full-Paper Scan & Download PDF */}
          <View style={styles.card}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <Text style={styles.sectionTitle}>Full-Paper Scan</Text>
              <TouchableOpacity
                onPress={() => void Linking.openURL(getReviewPdfDownloadUrl(report.review_id))}
                style={{
                  backgroundColor: COLORS.primary,
                  paddingHorizontal: 10,
                  paddingVertical: 6,
                  borderRadius: 8,
                }}
              >
                <Text style={{ color: '#FFFFFF', fontSize: 12, fontWeight: '700' }}>
                  Download PDF
                </Text>
              </TouchableOpacity>
            </View>
            <View style={styles.meteringGrid}>
              <MeterCell label="Mode" value="Full Paper" />
              <MeterCell
                label="Analyzed"
                value={`${report.analyzed_pages} / ${report.total_pages} pg`}
              />
              <MeterCell
                label="Advisory"
                value={(report.suggested_decision || 'N/A').replace('_', ' ')}
              />
            </View>
          </View>

          {/* 6 Dimension Cards */}
          <Text style={styles.groupHeading}>
            6 Quality Dimensions ({Object.keys(report.dimensions).length})
          </Text>
          {Object.entries(report.dimensions).map(([key, dim]) => (
            <DimensionCard key={key} dimKey={key} dim={dim} />
          ))}

          {/* 14-Field Question Evidence Cards */}
          <View style={styles.questionHeaderRow}>
            <Text style={styles.groupHeading}>
              Question Evidence ({report.question_responses.length})
            </Text>
            <TouchableOpacity
              onPress={() => setShowAllQuestions((prev) => !prev)}
            >
              <Text style={styles.toggleLink}>
                {showAllQuestions ? 'Collapse' : 'Expand'}
              </Text>
            </TouchableOpacity>
          </View>

          {showAllQuestions &&
            report.question_responses.map((qr) => (
              <QuestionEvidenceCard
                key={`${qr.question_id}-${qr.review_dimension}`}
                item={qr}
              />
            ))}
        </View>
      )}
    </ScrollView>
  );
}

function MeterCell({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.meterCell}>
      <Text style={styles.meterLabel}>{label}</Text>
      <Text style={styles.meterValue}>{value}</Text>
    </View>
  );
}

function DimensionCard({
  dimKey,
  dim,
}: {
  dimKey: string;
  dim: DimensionBreakdown;
}) {
  const bandStyle = getBandStyle(dim.band);
  return (
    <View style={styles.card}>
      <View style={styles.dimHeader}>
        <View style={{ flex: 1, paddingRight: 8 }}>
          <Text style={styles.dimTitle}>{dim.label || dimKey}</Text>
          <Text style={styles.dimSub}>
            Weight: {dim.percentage_weight.toFixed(1)}% • Contribution:{' '}
            {dim.weighted_contribution.toFixed(1)} • Confidence:{' '}
            {(dim.confidence * 100).toFixed(0)}%
          </Text>
        </View>
        <View style={styles.dimScoreCol}>
          <Text style={styles.dimScore}>
            {dim.score !== null ? dim.score.toFixed(1) : 'N/A'}
          </Text>
          <View style={[styles.smallBadge, { backgroundColor: bandStyle.bg }]}>
            <Text style={[styles.smallBadgeText, { color: bandStyle.text }]}>
              {dim.band}
            </Text>
          </View>
        </View>
      </View>
      {Boolean(dim.summary) && (
        <Text style={styles.dimSummary}>{dim.summary}</Text>
      )}
    </View>
  );
}

function QuestionEvidenceCard({ item }: { item: QuestionReviewResponse }) {
  const statusStyle = getBandStyle(item.assessment_status);
  return (
    <View style={styles.card}>
      <View style={styles.qTopRow}>
        <Text style={styles.qId}>
          {item.question_id} • {item.review_dimension}
        </Text>
        <View style={[styles.smallBadge, { backgroundColor: statusStyle.bg }]}>
          <Text style={[styles.smallBadgeText, { color: statusStyle.text }]}>
            {item.assessment_status} ({item.score ?? 'N/A'}/5)
          </Text>
        </View>
      </View>

      <Text style={styles.qText}>{item.question_text}</Text>

      <View style={styles.quoteBox}>
        <Text style={styles.quoteLabel}>Evidence Quote</Text>
        <Text style={styles.quoteText}>
          {item.evidence_quote || 'No quote extracted.'}
        </Text>
      </View>

      <Text style={styles.qField}>
        <Text style={styles.qFieldLabel}>Location: </Text>
        Page {item.page_number ?? 'N/A'} • Section:{' '}
        {item.section_name || 'N/A'}
      </Text>
      <Text style={styles.qField}>
        <Text style={styles.qFieldLabel}>Recommendation: </Text>
        {item.recommendation || 'None'}
      </Text>
      <Text style={styles.qField}>
        <Text style={styles.qFieldLabel}>Supporting DOIs: </Text>
        {item.supporting_source_dois.length > 0
          ? item.supporting_source_dois.join(', ')
          : 'None'}
      </Text>
      <Text style={styles.qMetaFooter}>
        Paper: {item.paper_id} • Confidence:{' '}
        {(item.confidence * 100).toFixed(0)}% • Model: {item.model_version} •{' '}
        {item.review_timestamp}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.bg,
  },
  content: {
    padding: 16,
    paddingBottom: 36,
    gap: 12,
  },
  card: {
    backgroundColor: COLORS.card,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: 14,
    gap: 8,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: COLORS.text,
  },
  modeRow: {
    flexDirection: 'row',
    gap: 8,
  },
  modeButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: 10,
    borderRadius: 8,
    backgroundColor: COLORS.neutralBg,
  },
  modeButtonActive: {
    backgroundColor: COLORS.primary,
  },
  modeButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  modeButtonTextActive: {
    color: COLORS.card,
  },
  label: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.textSecondary,
    marginTop: 4,
  },
  input: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: COLORS.text,
    backgroundColor: COLORS.bg,
  },
  textArea: {
    minHeight: 130,
  },
  pickerBox: {
    gap: 8,
    marginTop: 4,
  },
  pickButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    borderWidth: 1,
    borderColor: COLORS.primaryBorder,
    backgroundColor: COLORS.primaryLight,
    borderRadius: 8,
    paddingVertical: 12,
  },
  pickButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.primary,
  },
  helperText: {
    fontSize: 12,
    color: COLORS.textMuted,
  },
  fileChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: COLORS.neutralBg,
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderRadius: 8,
  },
  fileChipText: {
    flex: 1,
    fontSize: 13,
    color: COLORS.text,
    fontWeight: '500',
  },
  switchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingTop: 4,
  },
  switchTextWrap: {
    flex: 1,
    paddingRight: 12,
  },
  switchLabel: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.text,
  },
  errorBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.dangerBg,
    padding: 10,
    borderRadius: 8,
  },
  errorText: {
    flex: 1,
    fontSize: 13,
    color: COLORS.danger,
  },
  submitButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    backgroundColor: COLORS.primary,
    borderRadius: 10,
    paddingVertical: 13,
    marginTop: 4,
  },
  submitButtonDisabled: {
    opacity: 0.7,
  },
  submitButtonText: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.card,
  },
  reportSection: {
    gap: 12,
  },
  scoreHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  caption: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.textMuted,
    letterSpacing: 0.6,
  },
  overallScore: {
    fontSize: 32,
    fontWeight: '800',
    color: COLORS.text,
  },
  scoreOutOf: {
    fontSize: 16,
    fontWeight: '500',
    color: COLORS.textMuted,
  },
  bandBadge: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 999,
  },
  bandBadgeText: {
    fontSize: 13,
    fontWeight: '700',
  },
  metaLine: {
    fontSize: 12,
    color: COLORS.textMuted,
  },
  disclaimerBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: COLORS.warningBg,
    borderRadius: 10,
    padding: 12,
  },
  disclaimerText: {
    flex: 1,
    fontSize: 12,
    color: COLORS.warning,
    lineHeight: 17,
  },
  meteringGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  meterCell: {
    flexBasis: '48%',
    backgroundColor: COLORS.neutralBg,
    borderRadius: 8,
    padding: 10,
  },
  meterLabel: {
    fontSize: 11,
    color: COLORS.textMuted,
    fontWeight: '600',
  },
  meterValue: {
    fontSize: 14,
    color: COLORS.text,
    fontWeight: '700',
    marginTop: 2,
  },
  groupHeading: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.text,
    marginTop: 4,
  },
  dimHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
  },
  dimTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.text,
  },
  dimSub: {
    fontSize: 12,
    color: COLORS.textMuted,
    marginTop: 2,
  },
  dimScoreCol: {
    alignItems: 'flex-end',
    gap: 4,
  },
  dimScore: {
    fontSize: 18,
    fontWeight: '800',
    color: COLORS.text,
  },
  smallBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
  },
  smallBadgeText: {
    fontSize: 11,
    fontWeight: '700',
  },
  dimSummary: {
    fontSize: 13,
    color: COLORS.textSecondary,
    lineHeight: 18,
  },
  questionHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 4,
  },
  toggleLink: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.primary,
  },
  qTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  qId: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.primary,
  },
  qText: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.text,
    lineHeight: 20,
  },
  quoteBox: {
    backgroundColor: COLORS.neutralBg,
    borderRadius: 8,
    padding: 10,
    gap: 4,
  },
  quoteLabel: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.textMuted,
    textTransform: 'uppercase',
  },
  quoteText: {
    fontSize: 13,
    fontStyle: 'italic',
    color: COLORS.textSecondary,
    lineHeight: 18,
  },
  qField: {
    fontSize: 13,
    color: COLORS.textSecondary,
    lineHeight: 18,
  },
  qFieldLabel: {
    fontWeight: '700',
    color: COLORS.text,
  },
  qMetaFooter: {
    fontSize: 11,
    color: COLORS.textMuted,
    marginTop: 2,
  },
  labelRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  charCount: {
    fontSize: 11,
    color: COLORS.textMuted,
    fontWeight: '600',
  },
  refreshLink: {
    fontSize: 12,
    color: COLORS.primary,
    fontWeight: '600',
  },
  llmRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  llmChip: {
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: COLORS.border,
    backgroundColor: COLORS.neutralBg,
    maxWidth: '100%',
  },
  llmChipActive: {
    borderColor: COLORS.primary,
    backgroundColor: COLORS.primary,
  },
  llmChipText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  llmChipTextActive: {
    color: COLORS.card,
  },
});
