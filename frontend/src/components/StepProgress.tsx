/**
 * StepProgress.tsx
 * Top HUD bar showing task name, current step, and progress bar.
 */

import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { SessionState } from '../utils/types';

interface Props {
  state: SessionState | null;
  agentSpeaking: boolean;
}

export function StepProgress({ state, agentSpeaking }: Props) {
  if (!state) return null;

  const pct = state.total_steps > 0
    ? Math.min(100, Math.round((state.current_step / state.total_steps) * 100))
    : 0;

  return (
    <View style={styles.container}>
      {/* Task name */}
      <View style={styles.topRow}>
        <Text style={styles.taskName} numberOfLines={1}>{state.task_description}</Text>
        {agentSpeaking && (
          <View style={styles.speakingBadge}>
            <Text style={styles.speakingDot}>●</Text>
            <Text style={styles.speakingText}>Speaking</Text>
          </View>
        )}
      </View>

      {/* Step label */}
      <Text style={styles.stepLabel}>
        {state.total_steps > 0
          ? `Step ${state.current_step} of ${state.total_steps}`
          : state.current_step > 0 ? `Step ${state.current_step}` : 'Ready'}
      </Text>

      {/* Progress bar */}
      {state.total_steps > 0 && (
        <View style={styles.track}>
          <View style={[styles.fill, { width: `${pct}%` }]} />
        </View>
      )}

      {/* Hazard badges */}
      {state.active_hazards.length > 0 && (
        <View style={styles.hazardRow}>
          {state.active_hazards.slice(0, 3).map((h, i) => (
            <View key={i} style={styles.hazardBadge}>
              <Text style={styles.hazardText}>⚠ {h}</Text>
            </View>
          ))}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    position: 'absolute',
    top: 52, left: 14, right: 14,
    backgroundColor: 'rgba(5, 10, 20, 0.78)',
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: 'rgba(0, 220, 130, 0.25)',
  },
  topRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 4,
  },
  taskName: {
    color: '#e0ffe8',
    fontSize: 13,
    fontWeight: '700',
    flex: 1,
    letterSpacing: 0.4,
  },
  speakingBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: 'rgba(0,220,130,0.18)',
    borderRadius: 10,
    paddingHorizontal: 8,
    paddingVertical: 2,
    marginLeft: 8,
    gap: 4,
  },
  speakingDot:  { color: '#00dc82', fontSize: 8 },
  speakingText: { color: '#00dc82', fontSize: 10, fontWeight: '600' },
  stepLabel: {
    color: 'rgba(255,255,255,0.55)',
    fontSize: 11,
    marginBottom: 6,
  },
  track: {
    height: 3,
    backgroundColor: 'rgba(255,255,255,0.12)',
    borderRadius: 2,
    overflow: 'hidden',
  },
  fill: {
    height: 3,
    backgroundColor: '#00dc82',
    borderRadius: 2,
  },
  hazardRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginTop: 6,
    gap: 4,
  },
  hazardBadge: {
    backgroundColor: 'rgba(255, 60, 60, 0.25)',
    borderRadius: 6,
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderWidth: 1,
    borderColor: 'rgba(255,60,60,0.4)',
  },
  hazardText: { color: '#ff8080', fontSize: 9, fontWeight: '600' },
});
