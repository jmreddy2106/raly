import React, { useState } from 'react';
import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { Ionicons } from '@expo/vector-icons';

import {
  analyzeTextForReview,
  uploadDocumentForReview,
} from '../services/api';
import {
  DimensionBreakdown,
  QuestionReviewResponse,
  ReviewResponse,
} from '../types/raly';
import { COLORS, getBandStyle } from '../theme';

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
  const [paidAccess, setPaidAccess] = useState(false);
  const [pickedFile, setPickedFile] = useState<PickedFile | null>(null);

  const [manuscriptText, setManuscriptText] = useState('');
  const [totalPagesInput, setTotalPagesInput] = useState('4');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<ReviewResponse | null>(null);
  const [showAllQuestions, setShowAllQuestions] = useState(true);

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
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to open document picker.',
      );
    }
  };

  const handleRunReview = async () => {
    setError(null);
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
          paperId,
          paidAccess,
        );
      } else {
        if (!manuscriptText.trim()) {
          setError('Please enter manuscript text to analyze.');
          setLoading(false);
          return;
        }
        const parsedPages = Math.max(1, parseInt(totalPagesInput, 10) || 1);
        response = await analyzeTextForReview({
          paper_id: paperId || 'text-draft',
          text: manuscriptText,
          total_pages: parsedPages,
          paid_access: paidAccess,
        });
      }
      setReport(response);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Review request failed.',
      );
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

        <Text style={styles.label}>Paper ID</Text>
        <TextInput
          style={styles.input}
          value={paperId}
          onChangeText={setPaperId}
          placeholder="e.g. uploaded-paper or arxiv:2401.00001"
          placeholderTextColor={COLORS.textMuted}
          autoCapitalize="none"
        />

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

        {/* SaaS Metering Toggle */}
        <View style={styles.switchRow}>
          <View style={styles.switchTextWrap}>
            <Text style={styles.switchLabel}>Paid Access (Full Paper)</Text>
            <Text style={styles.helperText}>
              {paidAccess
                ? 'Pay-as-you-go: analyzes all pages'
                : 'Free tier: analyzes first 2 pages'}
            </Text>
          </View>
          <Switch
            value={paidAccess}
            onValueChange={setPaidAccess}
            trackColor={{ false: '#CBD5E1', true: '#93C5FD' }}
            thumbColor={paidAccess ? COLORS.primary : '#F8FAFC'}
          />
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

          {/* SaaS Metering Summary */}
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>SaaS Page Metering</Text>
            <View style={styles.meteringGrid}>
              <MeterCell label="Tier" value={report.billing_tier} />
              <MeterCell
                label="Analyzed"
                value={`${report.analyzed_pages} / ${report.total_pages} pg`}
              />
              <MeterCell
                label="Free Used"
                value={`${report.free_pages_used} pg`}
              />
              <MeterCell
                label="Billable"
                value={`${report.billable_pages} pg`}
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
});
