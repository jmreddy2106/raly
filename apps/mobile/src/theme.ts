export const COLORS = {
  bg: '#F8FAFC',
  card: '#FFFFFF',
  border: '#E2E8F0',
  text: '#0F172A',
  textSecondary: '#475569',
  textMuted: '#64748B',
  primary: '#2563EB',
  primaryLight: '#EFF6FF',
  primaryBorder: '#BFDBFE',
  success: '#15803D',
  successBg: '#DCFCE7',
  info: '#0369A1',
  infoBg: '#E0F2FE',
  warning: '#B45309',
  warningBg: '#FEF3C7',
  orange: '#C2410C',
  orangeBg: '#FFEDD5',
  danger: '#B91C1C',
  dangerBg: '#FEE2E2',
  neutralBg: '#F1F5F9',
};

export interface BandStyle {
  text: string;
  bg: string;
}

export function getBandStyle(band?: string | null): BandStyle {
  switch (band) {
    case 'Excellent':
      return { text: COLORS.success, bg: COLORS.successBg };
    case 'Good':
      return { text: COLORS.info, bg: COLORS.infoBg };
    case 'Needs improvement':
      return { text: COLORS.warning, bg: COLORS.warningBg };
    case 'Weak':
      return { text: COLORS.orange, bg: COLORS.orangeBg };
    case 'Major concerns':
      return { text: COLORS.danger, bg: COLORS.dangerBg };
    default:
      return { text: COLORS.textSecondary, bg: COLORS.neutralBg };
  }
}
