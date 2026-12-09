import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { fetchRubric } from '../services/api';
import { RubricResponse } from '../types/raly';
import { COLORS, getBandStyle } from '../theme';

export function RubricScreen() {
  const [rubric, setRubric] = useState<RubricResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRubric = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const data = await fetchRubric();
      setRubric(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load scoring rubric.',
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadRubric(false);
  }, [loadRubric]);

  if (loading && !rubric) {
    return (
      <View style={styles.centered}>
        <ActivityIndicator size="large" color={COLORS.primary} />
        <Text style={styles.loadingText}>Loading Raly Rubric...</Text>
      </View>
    );
  }

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={() => loadRubric(true)}
        />
      }
    >
      {error && (
        <View style={styles.errorCard}>
          <Ionicons name="alert-circle" size={18} color={COLORS.danger} />
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity
            style={styles.retryBtn}
            onPress={() => loadRubric(false)}
          >
            <Text style={styles.retryBtnText}>Retry</Text>
          </TouchableOpacity>
        </View>
      )}

      {rubric && (
        <>
          {/* Overview */}
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>
              Rubric {rubric.rubric_version}
            </Text>
            <Text style={styles.metaText}>
              Free Page Allowance: {rubric.free_page_allowance} pages • Raw
              Weight Sum: {(rubric.raw_weight_sum * 100).toFixed(0)}% (normalized
              to 100%)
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
              {rubric.calibration_disclaimer}
            </Text>
          </View>

          {/* Scoring Formulas */}
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Scoring Formulas</Text>
            <View style={styles.formulaBox}>
              <Text style={styles.formulaTitle}>1. Dimension Score (0–100)</Text>
              <Text style={styles.formulaCode}>
                D_j = (sum(s_i) / (5 * n)) * 100
              </Text>
              <Text style={styles.formulaDesc}>
                Computed from applicable 1–5 questionnaire scores s_i across n
                applicable questions in dimension j.
              </Text>
            </View>
            <View style={styles.formulaBox}>
              <Text style={styles.formulaTitle}>2. Overall Quality Score (0–100)</Text>
              <Text style={styles.formulaCode}>
                Q = sum(w_j * D_j / 100)
              </Text>
              <Text style={styles.formulaDesc}>
                Weighted sum using normalized percentage weights w_j over
                applicable dimensions.
              </Text>
            </View>
          </View>

          {/* 6 Dimensions */}
          <Text style={styles.groupHeading}>
            6 Evaluation Dimensions ({Object.keys(rubric.dimensions).length})
          </Text>
          {Object.entries(rubric.dimensions).map(([key, dim]) => (
            <View key={key} style={styles.card}>
              <Text style={styles.dimTitle}>{dim.label}</Text>
              <Text style={styles.dimKey}>Key: {key}</Text>
              <View style={styles.weightRow}>
                <WeightPill
                  label="Suggested"
                  value={`${(dim.suggested_weight * 100).toFixed(0)}%`}
                />
                <WeightPill
                  label="Percentage"
                  value={`${dim.percentage_weight.toFixed(2)}%`}
                />
                <WeightPill
                  label="Normalized"
                  value={dim.normalized_weight.toFixed(4)}
                />
              </View>
            </View>
          ))}

          {/* Descriptive Bands */}
          <Text style={styles.groupHeading}>Descriptive Bands</Text>
          <View style={styles.card}>
            {rubric.descriptive_bands.map((band) => {
              const bandStyle = getBandStyle(band.label);
              return (
                <View key={band.label} style={styles.bandRow}>
                  <View
                    style={[
                      styles.bandBadge,
                      { backgroundColor: bandStyle.bg },
                    ]}
                  >
                    <Text
                      style={[
                        styles.bandBadgeText,
                        { color: bandStyle.text },
                      ]}
                    >
                      {band.label}
                    </Text>
                  </View>
                  <Text style={styles.bandRange}>
                    {band.min_score} – {band.max_score}
                  </Text>
                </View>
              );
            })}
          </View>
        </>
      )}
    </ScrollView>
  );
}

function WeightPill({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.weightPill}>
      <Text style={styles.weightLabel}>{label}</Text>
      <Text style={styles.weightValue}>{value}</Text>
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
  centered: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: COLORS.bg,
    gap: 10,
  },
  loadingText: {
    fontSize: 14,
    color: COLORS.textMuted,
  },
  errorCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.dangerBg,
    borderRadius: 10,
    padding: 12,
  },
  errorText: {
    flex: 1,
    fontSize: 13,
    color: COLORS.danger,
  },
  retryBtn: {
    backgroundColor: COLORS.danger,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6,
  },
  retryBtnText: {
    color: COLORS.card,
    fontSize: 12,
    fontWeight: '700',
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
  metaText: {
    fontSize: 13,
    color: COLORS.textSecondary,
    lineHeight: 19,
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
  formulaBox: {
    backgroundColor: COLORS.neutralBg,
    borderRadius: 8,
    padding: 10,
    gap: 4,
  },
  formulaTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.text,
  },
  formulaCode: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.primary,
    fontFamily: 'Courier',
  },
  formulaDesc: {
    fontSize: 12,
    color: COLORS.textSecondary,
    lineHeight: 17,
  },
  groupHeading: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.text,
    marginTop: 4,
  },
  dimTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.text,
  },
  dimKey: {
    fontSize: 12,
    color: COLORS.textMuted,
  },
  weightRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 4,
  },
  weightPill: {
    flex: 1,
    backgroundColor: COLORS.neutralBg,
    borderRadius: 8,
    padding: 8,
  },
  weightLabel: {
    fontSize: 11,
    color: COLORS.textMuted,
    fontWeight: '600',
  },
  weightValue: {
    fontSize: 14,
    color: COLORS.text,
    fontWeight: '700',
    marginTop: 2,
  },
  bandRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingVertical: 4,
  },
  bandBadge: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
  },
  bandBadgeText: {
    fontSize: 13,
    fontWeight: '700',
  },
  bandRange: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
});
