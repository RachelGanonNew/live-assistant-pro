/**
 * Transcript.tsx
 * Scrollable live conversation log at the bottom of the screen.
 */

import React, { useEffect, useRef } from 'react';
import {
  ScrollView, StyleSheet, Text, View,
} from 'react-native';
import type { TranscriptEntry } from '../utils/types';

interface Props {
  entries: TranscriptEntry[];
}

export function Transcript({ entries }: Props) {
  const scrollRef = useRef<ScrollView>(null);

  useEffect(() => {
    scrollRef.current?.scrollToEnd({ animated: true });
  }, [entries]);

  return (
    <ScrollView
      ref={scrollRef}
      style={styles.scroll}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      {entries.map(e => (
        <View key={e.id} style={[styles.row, e.isAlert && styles.alertRow]}>
          <Text style={[styles.text,
            e.role === 'agent'  && styles.agentText,
            e.role === 'user'   && styles.userText,
            e.role === 'system' && styles.systemText,
            e.isAlert           && styles.alertText,
          ]}>
            {e.content}
          </Text>
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll:   { maxHeight: 150 },
  content:  { paddingHorizontal: 14, paddingVertical: 8, gap: 3 },
  row:      { paddingVertical: 2 },
  alertRow: {
    backgroundColor: 'rgba(255,50,50,0.12)',
    borderRadius: 6,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderLeftWidth: 3,
    borderLeftColor: '#ff3333',
  },
  text:       { fontSize: 13, lineHeight: 19, color: 'rgba(255,255,255,0.6)' },
  agentText:  { color: '#a8f0c6', fontWeight: '500' },
  userText:   { color: '#90c8ff' },
  systemText: { color: 'rgba(255,255,255,0.38)', fontStyle: 'italic' },
  alertText:  { color: '#ff9090', fontWeight: '600' },
});
