/**
 * AlertBanner.tsx
 * Full-screen flash overlay for safety-critical alerts (STOP commands).
 */

import React, { useEffect, useRef } from 'react';
import {
  Animated, StyleSheet, Text, TouchableOpacity, View,
} from 'react-native';
import type { AlertMessage } from '../utils/types';

interface Props {
  alert: AlertMessage | null;
  onDismiss: () => void;
}

export function AlertBanner({ alert, onDismiss }: Props) {
  const opacity   = useRef(new Animated.Value(0)).current;
  const translateY = useRef(new Animated.Value(-20)).current;

  useEffect(() => {
    if (alert) {
      Animated.parallel([
        Animated.spring(opacity,    { toValue: 1, useNativeDriver: true }),
        Animated.spring(translateY, { toValue: 0, useNativeDriver: true }),
      ]).start();
    } else {
      Animated.parallel([
        Animated.timing(opacity,    { toValue: 0, duration: 250, useNativeDriver: true }),
        Animated.timing(translateY, { toValue: -20, duration: 250, useNativeDriver: true }),
      ]).start();
    }
  }, [alert]);

  if (!alert) return null;

  return (
    <Animated.View style={[styles.container, { opacity, transform: [{ translateY }] }]}>
      <View style={styles.card}>
        <View style={styles.iconRow}>
          <Text style={styles.icon}>⛔</Text>
          <Text style={styles.stopLabel}>STOP</Text>
        </View>
        <Text style={styles.content}>{alert.content}</Text>
        <TouchableOpacity style={styles.dismissBtn} onPress={onDismiss}>
          <Text style={styles.dismissText}>I UNDERSTAND — CONTINUE</Text>
        </TouchableOpacity>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  container: {
    position: 'absolute',
    top: 0, left: 0, right: 0, bottom: 0,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: 'rgba(180, 0, 0, 0.82)',
    zIndex: 999,
    padding: 24,
  },
  card: {
    backgroundColor: '#1a0000',
    borderRadius: 16,
    padding: 28,
    borderWidth: 2,
    borderColor: '#ff3333',
    alignItems: 'center',
    maxWidth: 360,
    width: '100%',
  },
  iconRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
    gap: 10,
  },
  icon: { fontSize: 32 },
  stopLabel: {
    fontSize: 32,
    fontWeight: '900',
    color: '#ff3333',
    letterSpacing: 6,
  },
  content: {
    color: '#ffcccc',
    fontSize: 16,
    lineHeight: 24,
    textAlign: 'center',
    marginBottom: 24,
  },
  dismissBtn: {
    backgroundColor: '#ff3333',
    paddingHorizontal: 24,
    paddingVertical: 12,
    borderRadius: 8,
  },
  dismissText: {
    color: '#fff',
    fontWeight: '700',
    fontSize: 13,
    letterSpacing: 1.5,
  },
});
