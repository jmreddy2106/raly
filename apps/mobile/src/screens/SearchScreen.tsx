import React, { useState } from 'react';
import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { ingestByDoi, searchSemantic } from '../services/api';
import { IngestDOIResponse, SearchMatchResponse } from '../types/raly';
import { COLORS } from '../theme';

export function SearchScreen() {
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState('10');
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [matches, setMatches] = useState<SearchMatchResponse[] | null>(null);

  const [doi, setDoi] = useState('');
  const [ingestLoading, setIngestLoading] = useState(false);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [ingested, setIngested] = useState<IngestDOIResponse | null>(null);

  const handleSearch = async () => {
    if (!query.trim()) {
      setSearchError('Enter a search query first.');
      return;
    }
    setSearchError(null);
    setSearchLoading(true);
    try {
      const k = Math.min(100, Math.max(1, parseInt(topK, 10) || 10));
      const res = await searchSemantic(query, k);
      setMatches(res.matches);
    } catch (err) {
      setSearchError(
        err instanceof Error ? err.message : 'Semantic search failed.',
      );
    } finally {
      setSearchLoading(false);
    }
  };

  const handleIngestDoi = async () => {
    if (!doi.trim()) {
      setIngestError('Enter a DOI (e.g. 10.48550/arXiv.1706.03762).');
      return;
    }
    setIngestError(null);
    setIngestLoading(true);
    try {
      const res = await ingestByDoi(doi);
      setIngested(res);
    } catch (err) {
      setIngestError(
        err instanceof Error ? err.message : 'DOI ingestion failed.',
      );
    } finally {
      setIngestLoading(false);
    }
  };

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      {/* Semantic Search Card */}
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>pgvector Semantic Search</Text>
        <Text style={styles.helperText}>
          Search indexed manuscript chunks by meaning across your Raly corpus.
        </Text>

        <TextInput
          style={styles.input}
          value={query}
          onChangeText={setQuery}
          placeholder="e.g. transformer self-attention ablation study"
          placeholderTextColor={COLORS.textMuted}
          returnKeyType="search"
          onSubmitEditing={handleSearch}
        />

        <View style={styles.row}>
          <View style={styles.topKWrap}>
            <Text style={styles.label}>Top K</Text>
            <TextInput
              style={styles.input}
              value={topK}
              onChangeText={setTopK}
              keyboardType="number-pad"
              placeholder="10"
              placeholderTextColor={COLORS.textMuted}
            />
          </View>
          <TouchableOpacity
            style={[
              styles.primaryButton,
              styles.searchBtn,
              searchLoading && styles.disabledBtn,
            ]}
            onPress={handleSearch}
            disabled={searchLoading}
          >
            {searchLoading ? (
              <ActivityIndicator color={COLORS.card} />
            ) : (
              <>
                <Ionicons name="search-outline" size={18} color={COLORS.card} />
                <Text style={styles.primaryButtonText}>Search</Text>
              </>
            )}
          </TouchableOpacity>
        </View>

        {searchError && (
          <View style={styles.errorBox}>
            <Ionicons name="alert-circle" size={16} color={COLORS.danger} />
            <Text style={styles.errorText}>{searchError}</Text>
          </View>
        )}
      </View>

      {/* DOI Ingestion Card */}
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Ingest Open-Access Paper by DOI</Text>
        <Text style={styles.helperText}>
          Resolve metadata, download PDF, and index chunks into pgvector.
        </Text>

        <TextInput
          style={styles.input}
          value={doi}
          onChangeText={setDoi}
          placeholder="e.g. 10.48550/arXiv.1706.03762"
          placeholderTextColor={COLORS.textMuted}
          autoCapitalize="none"
          returnKeyType="go"
          onSubmitEditing={handleIngestDoi}
        />

        <TouchableOpacity
          style={[
            styles.secondaryButton,
            ingestLoading && styles.disabledBtn,
          ]}
          onPress={handleIngestDoi}
          disabled={ingestLoading}
        >
          {ingestLoading ? (
            <ActivityIndicator color={COLORS.primary} />
          ) : (
            <>
              <Ionicons
                name="download-outline"
                size={18}
                color={COLORS.primary}
              />
              <Text style={styles.secondaryButtonText}>Ingest & Index DOI</Text>
            </>
          )}
        </TouchableOpacity>

        {ingestError && (
          <View style={styles.errorBox}>
            <Ionicons name="alert-circle" size={16} color={COLORS.danger} />
            <Text style={styles.errorText}>{ingestError}</Text>
          </View>
        )}

        {ingested && (
          <View style={styles.successBox}>
            <Text style={styles.successTitle}>{ingested.paper.title}</Text>
            <Text style={styles.successMeta}>
              Paper ID: {ingested.paper.paper_id} • Indexed Chunks:{' '}
              {ingested.indexed_chunks}
            </Text>
            <Text style={styles.successMeta}>
              Publisher: {ingested.paper.publisher || 'Unknown'} • Status:{' '}
              {ingested.paper.vector_status}
            </Text>
          </View>
        )}
      </View>

      {/* Search Results */}
      {matches !== null && (
        <View style={styles.resultsSection}>
          <Text style={styles.resultsHeading}>
            Search Results ({matches.length})
          </Text>
          {matches.length === 0 ? (
            <View style={styles.card}>
              <Text style={styles.helperText}>
                No matching chunks found. Try ingesting papers or broadening your
                query.
              </Text>
            </View>
          ) : (
            matches.map((match) => (
              <View key={match.chunk_id} style={styles.card}>
                <View style={styles.matchHeader}>
                  <Text style={styles.matchPaperId} numberOfLines={1}>
                    {match.paper_id}
                  </Text>
                  <View style={styles.scorePill}>
                    <Text style={styles.scorePillText}>
                      {(match.score * 100).toFixed(1)}%
                    </Text>
                  </View>
                </View>
                <Text style={styles.matchMeta}>
                  Chunk #{match.chunk_index}
                  {match.page_number !== null
                    ? ` • Page ${match.page_number}`
                    : ''}
                  {match.section_name ? ` • ${match.section_name}` : ''}
                </Text>
                <Text style={styles.matchContent}>{match.content}</Text>
              </View>
            ))
          )}
        </View>
      )}
    </ScrollView>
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
    gap: 10,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: COLORS.text,
  },
  helperText: {
    fontSize: 13,
    color: COLORS.textMuted,
    lineHeight: 18,
  },
  label: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textSecondary,
    marginBottom: 4,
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
  row: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 10,
  },
  topKWrap: {
    width: 88,
  },
  searchBtn: {
    flex: 1,
    height: 44,
  },
  primaryButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    backgroundColor: COLORS.primary,
    borderRadius: 10,
    paddingVertical: 12,
  },
  primaryButtonText: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.card,
  },
  secondaryButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    backgroundColor: COLORS.primaryLight,
    borderWidth: 1,
    borderColor: COLORS.primaryBorder,
    borderRadius: 10,
    paddingVertical: 12,
  },
  secondaryButtonText: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.primary,
  },
  disabledBtn: {
    opacity: 0.7,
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
  successBox: {
    backgroundColor: COLORS.successBg,
    borderRadius: 8,
    padding: 10,
    gap: 4,
  },
  successTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.success,
  },
  successMeta: {
    fontSize: 12,
    color: COLORS.textSecondary,
  },
  resultsSection: {
    gap: 10,
  },
  resultsHeading: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.text,
    marginTop: 4,
  },
  matchHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: 8,
  },
  matchPaperId: {
    flex: 1,
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.primary,
  },
  scorePill: {
    backgroundColor: COLORS.infoBg,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
  },
  scorePillText: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.info,
  },
  matchMeta: {
    fontSize: 12,
    color: COLORS.textMuted,
  },
  matchContent: {
    fontSize: 13,
    color: COLORS.textSecondary,
    lineHeight: 19,
  },
});
