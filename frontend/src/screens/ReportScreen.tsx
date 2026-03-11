/**
 * ReportScreen.tsx
 * Displays the technical session report generated when the user says "I'm finished."
 */

import React from 'react';
import {
  ScrollView, StyleSheet, Text, TouchableOpacity, View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { TechnicalReport } from '../utils/types';

interface Props {
  report: TechnicalReport;
  onClose: () => void;
}

const STATUS_COLORS: Record<string, string> = {
  completed:             '#00dc82',
  completed_with_issues: '#ffcc44',
  incomplete:            '#ff9940',
  aborted:               '#ff4444',
};

export function ReportScreen({ report, onClose }: Props) {
  const statusColor = STATUS_COLORS[report.overall_status] ?? '#fff';

  return (
    <SafeAreaView style={styles.root}>
      <ScrollView contentContainerStyle={styles.body} showsVerticalScrollIndicator={false}>

        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.title}>📋  Technical Report</Text>
          <View style={[styles.statusBadge, { borderColor: statusColor }]}>
            <Text style={[styles.statusText, { color: statusColor }]}>
              {report.overall_status.replace(/_/g, ' ').toUpperCase()}
            </Text>
          </View>
        </View>
        <Text style={styles.meta}>
          Generated {new Date(report.generated_at).toLocaleString()}
        </Text>

        {/* Stats row */}
        <View style={styles.statsRow}>
          {[
            ['Steps', report.steps_completed],
            ['Frames', report.frames_analysed],
            ['Alerts', report.alert_count],
            ['Captures', report.captures.length],
          ].map(([label, val]) => (
            <View key={String(label)} style={styles.statBox}>
              <Text style={styles.statVal}>{val}</Text>
              <Text style={styles.statLabel}>{label}</Text>
            </View>
          ))}
        </View>

        {/* Summary */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Summary</Text>
          <Text style={styles.sectionBody}>{report.summary}</Text>
        </View>

        {/* Hazards */}
        {report.hazards?.length > 0 && (
          <View style={styles.section}>
            <Text style={[styles.sectionTitle, { color: '#ff8080' }]}>⚠ Hazards Detected</Text>
            {report.hazards.map((h, i) => (
              <View key={i} style={styles.hazardRow}>
                <Text style={styles.bullet}>•</Text>
                <Text style={styles.hazardText}>{h}</Text>
              </View>
            ))}
          </View>
        )}

        {/* Captures */}
        {report.captures?.length > 0 && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Proof of Work ({report.captures.length})</Text>
            {report.captures.map((c, i) => (
              <View key={i} style={styles.captureRow}>
                <Text style={styles.captureStep}>Step {c.step}</Text>
                <Text style={styles.captureLabel}>{c.label}</Text>
                <Text style={styles.captureTs}>{new Date(c.ts).toLocaleTimeString()}</Text>
              </View>
            ))}
          </View>
        )}

        {/* Close */}
        <TouchableOpacity style={styles.closeBtn} onPress={onClose}>
          <Text style={styles.closeBtnText}>Back to Session</Text>
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root:  { flex: 1, backgroundColor: '#08111f' },
  body:  { padding: 20, paddingBottom: 40 },

  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 4 },
  title:  { color: '#e0ffe8', fontSize: 20, fontWeight: '800' },

  statusBadge: { borderWidth: 1.5, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 4 },
  statusText:  { fontSize: 11, fontWeight: '700', letterSpacing: 1 },

  meta: { color: 'rgba(255,255,255,0.35)', fontSize: 11, marginBottom: 20 },

  statsRow: { flexDirection: 'row', gap: 10, marginBottom: 24 },
  statBox:  {
    flex: 1, backgroundColor: 'rgba(255,255,255,0.06)',
    borderRadius: 10, padding: 14, alignItems: 'center',
  },
  statVal:   { color: '#00dc82', fontSize: 22, fontWeight: '800' },
  statLabel: { color: 'rgba(255,255,255,0.45)', fontSize: 10, marginTop: 2, fontWeight: '600' },

  section:      { marginBottom: 22 },
  sectionTitle: { color: '#a8f0c6', fontSize: 13, fontWeight: '700', marginBottom: 10, letterSpacing: 0.5 },
  sectionBody:  { color: 'rgba(255,255,255,0.72)', fontSize: 14, lineHeight: 22 },

  hazardRow: { flexDirection: 'row', gap: 8, marginBottom: 6 },
  bullet:    { color: '#ff8080', fontSize: 14 },
  hazardText:{ color: '#ffb0b0', fontSize: 13, lineHeight: 20, flex: 1 },

  captureRow: {
    flexDirection: 'row', alignItems: 'center', gap: 10,
    backgroundColor: 'rgba(255,255,255,0.05)',
    borderRadius: 8, padding: 10, marginBottom: 6,
  },
  captureStep:  { color: '#00dc82', fontSize: 11, fontWeight: '700', width: 44 },
  captureLabel: { color: 'rgba(255,255,255,0.75)', fontSize: 12, flex: 1 },
  captureTs:    { color: 'rgba(255,255,255,0.35)', fontSize: 10 },

  closeBtn: {
    marginTop: 24,
    backgroundColor: 'rgba(0,220,130,0.15)',
    borderWidth: 1.5, borderColor: '#00dc82',
    borderRadius: 12, padding: 16, alignItems: 'center',
  },
  closeBtnText: { color: '#00dc82', fontWeight: '700', fontSize: 15 },
});
