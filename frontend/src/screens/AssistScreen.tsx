/**
 * AssistScreen.tsx  —  Expo version
 *
 * Uses expo-camera instead of react-native-vision-camera.
 * Captures 1 JPEG frame/sec via ref.takePictureAsync() and sends to backend.
 * Everything else (HUD, transcript, alerts, report) is identical to the original.
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Animated, KeyboardAvoidingView, Platform,
  StyleSheet, Text, TextInput, TouchableOpacity, View,
} from 'react-native';
import { SafeAreaView }      from 'react-native-safe-area-context';
import { StatusBar }         from 'expo-status-bar';
import { CameraView, useCameraPermissions } from 'expo-camera';

import { AlertBanner }  from '../components/AlertBanner';
import { StepProgress } from '../components/StepProgress';
import { Transcript }   from '../components/Transcript';
import { ReportScreen } from './ReportScreen';
import { useLiveAssist } from '../hooks/useLiveAssist';

const STATUS_COLOR: Record<string, string> = {
  connected: '#00dc82', connecting: '#ffcc44',
  disconnected: '#888', error: '#ff4444',
};
const STATUS_LABEL: Record<string, string> = {
  connected: 'LIVE', connecting: 'CONNECTING…',
  disconnected: 'OFFLINE', error: 'ERROR',
};

export function AssistScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const [inputText,     setInputText]     = useState('');
  const [showReport,    setShowReport]    = useState(false);
  const [taskName,      setTaskName]      = useState('General technical assistance');
  const [productName,   setProductName]   = useState('');
  const [totalStepsStr, setTotalStepsStr] = useState('0');
  const [sessionInitSent, setSessionInitSent] = useState(false);
  const pulseAnim = useRef(new Animated.Value(1)).current;
  const cameraRef = useRef<CameraView>(null);
  const frameTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  const {
    connStatus, sessionState, report, captures, transcript,
    activeAlert, agentSpeaking,
    sendVideoFrame, sendText, initSession, dismissAlert,
  } = useLiveAssist();

  // ── Pulsing animation while agent speaks ───────────────────────────────────
  useEffect(() => {
    if (agentSpeaking) {
      Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, { toValue: 1.4, duration: 600, useNativeDriver: true }),
          Animated.timing(pulseAnim, { toValue: 1.0, duration: 600, useNativeDriver: true }),
        ])
      ).start();
    } else {
      pulseAnim.stopAnimation();
      pulseAnim.setValue(1);
    }
  }, [agentSpeaking]);

  // ── Show report screen when report is ready ────────────────────────────────
  useEffect(() => {
    if (report) setShowReport(true);
  }, [report]);

  // ── Capture 1 frame/sec and send to backend ────────────────────────────────
  useEffect(() => {
    if (!permission?.granted) return;

    frameTimer.current = setInterval(async () => {
      if (!cameraRef.current) return;
      try {
        const photo = await cameraRef.current.takePictureAsync({
          quality: 0.5,       // 50% JPEG quality — good balance for live guidance
          base64: true,
          skipProcessing: true,
        });
        if (photo?.base64) sendVideoFrame(photo.base64);
      } catch (_) {
        // Camera may not be ready yet — ignore
      }
    }, 1000);

    return () => {
      if (frameTimer.current) clearInterval(frameTimer.current);
    };
  }, [permission?.granted, sendVideoFrame]);

  // ── Send typed message ─────────────────────────────────────────────────────
  const handleSend = useCallback(() => {
    const t = inputText.trim();
    if (!t) return;
    sendText(t);
    setInputText('');
  }, [inputText, sendText]);

  // ── Kick off session context once, when user taps Start ────────────────────
  const handleStartSession = useCallback(() => {
    const steps = Number.parseInt(totalStepsStr || '0', 10);
    initSession(taskName.trim() || 'General technical assistance', productName.trim() || 'Unknown product', Number.isFinite(steps) && steps > 0 ? steps : 0);
    setSessionInitSent(true);
  }, [initSession, taskName, productName, totalStepsStr]);

  // ── Report overlay ─────────────────────────────────────────────────────────
  if (showReport && report) {
    return <ReportScreen report={report} onClose={() => setShowReport(false)} />;
  }

  // ── Permission gate ────────────────────────────────────────────────────────
  if (!permission) {
    return <View style={styles.gate} />;  // still loading
  }

  if (!permission.granted) {
    return (
      <View style={styles.gate}>
        <Text style={styles.gateTitle}>📷  Camera Access Required</Text>
        <Text style={styles.gateBody}>
          LiveAssist Pro needs your camera to watch what you're working on and guide you in real time.
        </Text>
        <TouchableOpacity style={styles.gateBtn} onPress={requestPermission}>
          <Text style={styles.gateBtnText}>Grant Permission</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <StatusBar style="light" />

      {/* ── Full-screen camera ───────────────────────────────────────────── */}
      <CameraView
        ref={cameraRef}
        style={StyleSheet.absoluteFill}
        facing="back"
      />

      {/* ── Scrims for readability ────────────────────────────────────── */}
      <View style={styles.topScrim}    pointerEvents="none" />
      <View style={styles.bottomScrim} pointerEvents="none" />

      {/* ── Step progress HUD ─────────────────────────────────────────── */}
      <StepProgress state={sessionState} agentSpeaking={agentSpeaking} />

      {/* ── Connection badge ───────────────────────────────────────────── */}
      <View style={styles.badge}>
        <Animated.View style={[
          styles.dot,
          {
            backgroundColor: STATUS_COLOR[connStatus],
            transform: [{ scale: agentSpeaking ? pulseAnim : 1 }],
          },
        ]} />
        <Text style={[styles.badgeText, { color: STATUS_COLOR[connStatus] }]}>
          {STATUS_LABEL[connStatus]}
        </Text>
      </View>

      {/* ── Captures counter ──────────────────────────────────────────── */}
      {captures.length > 0 && (
        <View style={styles.capturesBadge}>
          <Text style={styles.capturesBadgeText}>📸 {captures.length}</Text>
        </View>
      )}

      {/* ── Report button ─────────────────────────────────────────────── */}
      {report && (
        <TouchableOpacity style={styles.reportBtn} onPress={() => setShowReport(true)}>
          <Text style={styles.reportBtnText}>📋 View Report</Text>
        </TouchableOpacity>
      )}

      {/* ── Safety alert overlay ──────────────────────────────────────── */}
      <AlertBanner alert={activeAlert} onDismiss={dismissAlert} />

      {/* ── Bottom panel: transcript + text input ─────────────────────── */}
      <KeyboardAvoidingView
        style={styles.bottomPanel}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        {/* Session context row */}
        <View style={styles.contextRow}>
          <View style={styles.contextCol}>
            <Text style={styles.contextLabel}>Task</Text>
            <TextInput
              style={styles.contextInput}
              value={taskName}
              onChangeText={setTaskName}
              placeholder="e.g. Replace SSD in laptop"
              placeholderTextColor="rgba(255,255,255,0.35)"
            />
          </View>
          <View style={styles.contextCol}>
            <Text style={styles.contextLabel}>Product / Model</Text>
            <TextInput
              style={styles.contextInput}
              value={productName}
              onChangeText={setProductName}
              placeholder="e.g. Dell XPS 13 9310"
              placeholderTextColor="rgba(255,255,255,0.35)"
            />
          </View>
        </View>
        <View style={styles.contextRow}>
          <View style={[styles.contextCol, { flex: 0.7 }]}>
            <Text style={styles.contextLabel}>Total Steps (optional)</Text>
            <TextInput
              style={styles.contextInput}
              value={totalStepsStr}
              onChangeText={setTotalStepsStr}
              keyboardType="number-pad"
              placeholder="0"
              placeholderTextColor="rgba(255,255,255,0.35)"
            />
          </View>
          <TouchableOpacity
            style={[styles.startBtn, sessionInitSent && styles.startBtnDone]}
            onPress={handleStartSession}
          >
            <Text style={styles.startBtnText}>
              {sessionInitSent ? 'Context Updated' : 'Start Session'}
            </Text>
          </TouchableOpacity>
        </View>

        <Transcript entries={transcript} />
        <View style={styles.inputRow}>
          <TextInput
            style={styles.input}
            value={inputText}
            onChangeText={setInputText}
            placeholder="Ask a question or describe what you see…"
            placeholderTextColor="rgba(255,255,255,0.28)"
            returnKeyType="send"
            onSubmitEditing={handleSend}
            blurOnSubmit={false}
          />
          <TouchableOpacity
            style={[styles.sendBtn, !inputText.trim() && styles.sendBtnDisabled]}
            onPress={handleSend}
            disabled={!inputText.trim()}
          >
            <Text style={styles.sendBtnIcon}>↑</Text>
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#000' },

  topScrim: {
    position: 'absolute', top: 0, left: 0, right: 0, height: 200,
    backgroundColor: 'transparent',
  },
  bottomScrim: {
    position: 'absolute', bottom: 0, left: 0, right: 0, height: 340,
    backgroundColor: 'rgba(5,10,20,0.82)',
  },

  badge: {
    position: 'absolute', top: 56, right: 16,
    flexDirection: 'row', alignItems: 'center',
    backgroundColor: 'rgba(5,10,20,0.72)',
    borderRadius: 14, paddingHorizontal: 10, paddingVertical: 5, gap: 6,
  },
  dot:       { width: 8, height: 8, borderRadius: 4 },
  badgeText: { fontSize: 11, fontWeight: '800', letterSpacing: 1.2 },

  capturesBadge: {
    position: 'absolute', top: 100, right: 16,
    backgroundColor: 'rgba(5,10,20,0.72)',
    borderRadius: 10, paddingHorizontal: 10, paddingVertical: 4,
  },
  capturesBadgeText: { color: 'rgba(255,255,255,0.65)', fontSize: 11, fontWeight: '600' },

  reportBtn: {
    position: 'absolute', top: 130, right: 16,
    backgroundColor: 'rgba(0,220,130,0.18)',
    borderRadius: 10, paddingHorizontal: 10, paddingVertical: 5,
    borderWidth: 1, borderColor: 'rgba(0,220,130,0.4)',
  },
  reportBtnText: { color: '#00dc82', fontSize: 11, fontWeight: '700' },

  bottomPanel: { position: 'absolute', bottom: 0, left: 0, right: 0, paddingBottom: 12 },
  contextRow: {
    flexDirection: 'row',
    gap: 8,
    paddingHorizontal: 12,
    marginBottom: 8,
  },
  contextCol: {
    flex: 1,
  },
  contextLabel: {
    color: 'rgba(255,255,255,0.45)',
    fontSize: 11,
    marginBottom: 4,
  },
  contextInput: {
    backgroundColor: 'rgba(255,255,255,0.06)',
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 8,
    color: '#fff',
    fontSize: 12,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.14)',
  },
  startBtn: {
    flex: 0.9,
    alignSelf: 'flex-end',
    backgroundColor: '#00dc82',
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 10,
    justifyContent: 'center',
    alignItems: 'center',
  },
  startBtnDone: {
    backgroundColor: 'rgba(0,220,130,0.32)',
  },
  startBtnText: {
    color: '#08111f',
    fontWeight: '800',
    fontSize: 12,
    letterSpacing: 0.6,
  },
  inputRow: {
    flexDirection: 'row', alignItems: 'center',
    paddingHorizontal: 12, paddingTop: 8, gap: 8,
  },
  input: {
    flex: 1,
    backgroundColor: 'rgba(255,255,255,0.09)',
    borderRadius: 24, borderWidth: 1, borderColor: 'rgba(255,255,255,0.12)',
    paddingHorizontal: 18, paddingVertical: 12,
    color: '#fff', fontSize: 14,
  },
  sendBtn: {
    width: 46, height: 46, borderRadius: 23,
    backgroundColor: '#00dc82',
    justifyContent: 'center', alignItems: 'center',
  },
  sendBtnDisabled: { backgroundColor: 'rgba(0,220,130,0.25)' },
  sendBtnIcon:     { color: '#08111f', fontSize: 22, fontWeight: '800' },

  gate: {
    flex: 1, backgroundColor: '#08111f',
    justifyContent: 'center', alignItems: 'center', padding: 32,
  },
  gateTitle: { color: '#e0ffe8', fontSize: 22, fontWeight: '800', marginBottom: 12, textAlign: 'center' },
  gateBody:  { color: 'rgba(255,255,255,0.55)', fontSize: 15, textAlign: 'center', lineHeight: 22, marginBottom: 28 },
  gateBtn:   { backgroundColor: '#00dc82', borderRadius: 12, paddingHorizontal: 28, paddingVertical: 14 },
  gateBtnText: { color: '#08111f', fontWeight: '800', fontSize: 15 },
});
