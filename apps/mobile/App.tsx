import React, { useState } from 'react';
import {
  Image,
  Modal,
  SafeAreaView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { Ionicons } from '@expo/vector-icons';

import { RubricScreen } from './src/screens/RubricScreen';
import { SearchScreen } from './src/screens/SearchScreen';
import { UploadReviewScreen } from './src/screens/UploadReviewScreen';
import {
  ANDROID_EMULATOR_API_URL,
  DEFAULT_API_BASE_URL,
  getApiBaseUrl,
  resolveApiBaseUrl,
  setApiBaseUrl,
} from './src/services/api';
import { COLORS } from './src/theme';

type TabKey = 'review' | 'search' | 'rubric';

interface TabConfig {
  key: TabKey;
  label: string;
  title: string;
  icon: keyof typeof Ionicons.glyphMap;
  activeIcon: keyof typeof Ionicons.glyphMap;
}

const TABS: TabConfig[] = [
  {
    key: 'review',
    label: 'Upload & Review',
    title: 'Paper Quality Review',
    icon: 'document-text-outline',
    activeIcon: 'document-text',
  },
  {
    key: 'search',
    label: 'Search',
    title: 'Semantic Search & DOI',
    icon: 'search-outline',
    activeIcon: 'search',
  },
  {
    key: 'rubric',
    label: 'Rubric',
    title: 'Scoring Rubric',
    icon: 'list-outline',
    activeIcon: 'list',
  },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('review');
  const [settingsVisible, setSettingsVisible] = useState(false);
  const [apiUrlInput, setApiUrlInput] = useState(getApiBaseUrl());
  const [lanIpInput, setLanIpInput] = useState('');

  const currentTab = TABS.find((t) => t.key === activeTab) || TABS[0];

  const handleSaveApiUrl = () => {
    const updated = setApiBaseUrl(apiUrlInput);
    setApiUrlInput(updated);
    setSettingsVisible(false);
  };

  const applyPreset = (url: string) => {
    const updated = setApiBaseUrl(url);
    setApiUrlInput(updated);
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar style="dark" />

      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity
          style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}
          onPress={() => setActiveTab('review')}
          accessibilityLabel="Go to Raly Home"
        >
          <Image
            source={require('./assets/icon.png')}
            style={{ width: 34, height: 34, borderRadius: 8 }}
          />
          <View>
            <Text style={styles.brandTitle}>Raly</Text>
            <Text style={styles.headerSubtitle}>{currentTab.title}</Text>
          </View>
        </TouchableOpacity>
        <TouchableOpacity
          style={styles.settingsBtn}
          onPress={() => {
            setApiUrlInput(getApiBaseUrl());
            setSettingsVisible(true);
          }}
          accessibilityLabel="Configure API URL"
        >
          <Ionicons
            name="settings-outline"
            size={20}
            color={COLORS.textSecondary}
          />
        </TouchableOpacity>
      </View>

      {/* Active Screen */}
      <View style={styles.screenWrap}>
        {activeTab === 'review' && <UploadReviewScreen />}
        {activeTab === 'search' && <SearchScreen />}
        {activeTab === 'rubric' && <RubricScreen />}
      </View>

      {/* Bottom Tab Bar */}
      <View style={styles.tabBar}>
        {TABS.map((tab) => {
          const isActive = tab.key === activeTab;
          return (
            <TouchableOpacity
              key={tab.key}
              style={styles.tabItem}
              onPress={() => setActiveTab(tab.key)}
              activeOpacity={0.75}
            >
              <Ionicons
                name={isActive ? tab.activeIcon : tab.icon}
                size={22}
                color={isActive ? COLORS.primary : COLORS.textMuted}
              />
              <Text
                style={[styles.tabLabel, isActive && styles.tabLabelActive]}
              >
                {tab.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>

      {/* API Base URL Settings Modal */}
      <Modal
        visible={settingsVisible}
        animationType="slide"
        transparent
        onRequestClose={() => setSettingsVisible(false)}
      >
        <View style={styles.modalBackdrop}>
          <View style={styles.modalCard}>
            <Text style={styles.modalTitle}>Raly API Endpoint</Text>
            <Text style={styles.modalHelper}>
              Configure the FastAPI server URL. Use 10.0.2.2 on Android Emulator
              or your machine&apos;s LAN IP for a physical device.
            </Text>

            <TextInput
              style={styles.modalInput}
              value={apiUrlInput}
              onChangeText={setApiUrlInput}
              placeholder="http://localhost:8000"
              placeholderTextColor={COLORS.textMuted}
              autoCapitalize="none"
              autoCorrect={false}
            />

            <View style={styles.presetRow}>
              <TouchableOpacity
                style={styles.presetBtn}
                onPress={() => applyPreset(DEFAULT_API_BASE_URL)}
              >
                <Text style={styles.presetBtnText}>localhost:8000</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.presetBtn}
                onPress={() => applyPreset(ANDROID_EMULATOR_API_URL)}
              >
                <Text style={styles.presetBtnText}>Android 10.0.2.2</Text>
              </TouchableOpacity>
            </View>

            <View style={styles.lanRow}>
              <TextInput
                style={[styles.modalInput, { flex: 1 }]}
                value={lanIpInput}
                onChangeText={setLanIpInput}
                placeholder="Custom LAN IP (e.g. 192.168.1.42)"
                placeholderTextColor={COLORS.textMuted}
                autoCapitalize="none"
                autoCorrect={false}
              />
              <TouchableOpacity
                style={styles.presetBtn}
                onPress={() => {
                  if (lanIpInput.trim()) {
                    applyPreset(resolveApiBaseUrl(lanIpInput));
                  }
                }}
              >
                <Text style={styles.presetBtnText}>Use LAN</Text>
              </TouchableOpacity>
            </View>

            <View style={styles.modalActions}>
              <TouchableOpacity
                style={styles.cancelBtn}
                onPress={() => setSettingsVisible(false)}
              >
                <Text style={styles.cancelBtnText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.saveBtn}
                onPress={handleSaveApiUrl}
              >
                <Text style={styles.saveBtnText}>Save</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: COLORS.card,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    backgroundColor: COLORS.card,
  },
  brandTitle: {
    fontSize: 20,
    fontWeight: '800',
    color: COLORS.text,
  },
  headerSubtitle: {
    fontSize: 12,
    color: COLORS.textMuted,
    fontWeight: '500',
  },
  settingsBtn: {
    padding: 8,
    borderRadius: 8,
    backgroundColor: COLORS.neutralBg,
  },
  screenWrap: {
    flex: 1,
    backgroundColor: COLORS.bg,
  },
  tabBar: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: COLORS.border,
    backgroundColor: COLORS.card,
    paddingVertical: 8,
  },
  tabItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 3,
  },
  tabLabel: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.textMuted,
  },
  tabLabelActive: {
    color: COLORS.primary,
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(15, 23, 42, 0.45)',
    justifyContent: 'center',
    padding: 20,
  },
  modalCard: {
    backgroundColor: COLORS.card,
    borderRadius: 14,
    padding: 18,
    gap: 12,
  },
  modalTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: COLORS.text,
  },
  modalHelper: {
    fontSize: 13,
    color: COLORS.textMuted,
    lineHeight: 18,
  },
  modalInput: {
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: 8,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: COLORS.text,
    backgroundColor: COLORS.bg,
  },
  presetRow: {
    flexDirection: 'row',
    gap: 8,
  },
  lanRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  presetBtn: {
    backgroundColor: COLORS.primaryLight,
    borderWidth: 1,
    borderColor: COLORS.primaryBorder,
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderRadius: 8,
  },
  presetBtnText: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.primary,
  },
  modalActions: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: 10,
    marginTop: 4,
  },
  cancelBtn: {
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 8,
    backgroundColor: COLORS.neutralBg,
  },
  cancelBtnText: {
    fontSize: 14,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  saveBtn: {
    paddingHorizontal: 18,
    paddingVertical: 10,
    borderRadius: 8,
    backgroundColor: COLORS.primary,
  },
  saveBtnText: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.card,
  },
});
