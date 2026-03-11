/**
 * useLiveAssist.ts  —  Expo version
 *
 * Works on:  iPhone (Expo Go)  |  Android (Expo Go)  |  PC browser (expo --web)
 *
 * Replaced:
 *   react-native-audio-recorder-player  →  expo-av (Audio.Sound)
 *   react-native-fs                     →  expo-file-system
 *   react-native-haptic-feedback        →  expo-haptics
 *   react-native-vision-camera          →  expo-camera (in AssistScreen)
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { Audio }       from 'expo-av';
import * as FileSystem from 'expo-file-system';
import * as Haptics    from 'expo-haptics';

import type {
  AlertMessage, Capture, ConnectionStatus,
  SessionState, TechnicalReport, TranscriptEntry,
} from '../utils/types';

// ─── Config ───────────────────────────────────────────────────────────────────
// Change this to your backend IP when running on a real phone.
// On PC browser you can leave it as localhost.
const WS_URL            = 'ws://localhost:8000/ws/session';
const FRAME_INTERVAL_MS = 1000;   // 1 fps
const RECONNECT_DELAY   = 2500;

// ─────────────────────────────────────────────────────────────────────────────
export function useLiveAssist() {
  const [connStatus,    setConnStatus]    = useState<ConnectionStatus>('disconnected');
  const [sessionState,  setSessionState]  = useState<SessionState | null>(null);
  const [transcript,    setTranscript]    = useState<TranscriptEntry[]>([]);
  const [activeAlert,   setActiveAlert]   = useState<AlertMessage | null>(null);
  const [report,        setReport]        = useState<TechnicalReport | null>(null);
  const [captures,      setCaptures]      = useState<Capture[]>([]);
  const [agentSpeaking, setAgentSpeaking] = useState(false);

  const wsRef          = useRef<WebSocket | null>(null);
  const lastFrameTs    = useRef(0);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isUnmounted    = useRef(false);
  const audioQueue     = useRef<string[]>([]);   // queue of base64 PCM chunks
  const isPlaying      = useRef(false);
  const currentSound   = useRef<Audio.Sound | null>(null);

  // ── Audio session setup (iOS requires this) ────────────────────────────────
  useEffect(() => {
    Audio.setAudioModeAsync({
      allowsRecordingIOS:         false,
      playsInSilentModeIOS:       true,   // play even when phone is on silent
      staysActiveInBackground:    false,
      shouldDuckAndroid:          true,
    }).catch(() => {});
  }, []);

  // ── WebSocket connect ──────────────────────────────────────────────────────
  const connect = useCallback(() => {
    if (isUnmounted.current) return;
    setConnStatus('connecting');

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen    = () => { setConnStatus('connected'); addEntry('system', '🟢 Connected to LiveAssist Pro'); };
    ws.onmessage = (e) => handleMessage(JSON.parse(e.data));
    ws.onerror   = ()  => setConnStatus('error');
    ws.onclose   = ()  => {
      setConnStatus('disconnected');
      if (!isUnmounted.current)
        reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY);
    };
  }, []);

  useEffect(() => {
    isUnmounted.current = false;
    connect();
    return () => {
      isUnmounted.current = true;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
      currentSound.current?.unloadAsync().catch(() => {});
    };
  }, [connect]);

  // ── Incoming message handler ───────────────────────────────────────────────
  const handleMessage = useCallback(async (msg: any) => {
    switch (msg.type) {

      case 'ready':
        addEntry('system', msg.message);
        break;

      // Gemini audio response — raw PCM 24kHz base64
      case 'audio_response': {
        if (!msg.data) break;
        audioQueue.current.push(msg.data);
        if (!isPlaying.current) drainAudio();
        break;
      }

      case 'text_response':
        if (msg.content?.trim()) addEntry('agent', msg.content.trim());
        break;

      case 'state_update':
        setSessionState(msg.state);
        break;

      case 'alert':
        setActiveAlert({ severity: msg.severity, content: msg.content, timestamp: msg.timestamp });
        addEntry('agent', `⚠️ ${msg.content}`, true);
        // Haptic feedback — works on iOS and Android
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error).catch(() => {});
        break;

      case 'capture_saved': {
        const nowIso = new Date().toISOString();
        setCaptures(prev => [...prev, {
          filename: msg.filename,
          label: msg.label,
          step: sessionState?.current_step ?? 0,
          ts: nowIso,
          url: msg.url,
        }]);
        addEntry('system', `📸 Captured: ${msg.label}`);
        break;
      }

      case 'report':
        setReport(msg.report);
        addEntry('system', '📋 Technical report generated.');
        break;
    }
  }, [sessionState]);

  // ── Audio playback queue ───────────────────────────────────────────────────
  // Gemini sends raw PCM 16-bit 24kHz mono as base64.
  // expo-av cannot play raw PCM directly, so we save it as a temp WAV file
  // by prepending a minimal 44-byte WAV header, then play via Audio.Sound.
  const drainAudio = useCallback(async () => {
    if (isPlaying.current) return;
    const b64pcm = audioQueue.current.shift();
    if (!b64pcm) { isPlaying.current = false; setAgentSpeaking(false); return; }

    isPlaying.current = true;
    setAgentSpeaking(true);

    try {
      // Build a minimal WAV header for 24kHz 16-bit mono PCM
      const pcmBase64 = b64pcm;

      // Write base64 PCM to a temp file, then wrap in WAV
      const tmpPcm = FileSystem.cacheDirectory + `la_${Date.now()}.pcm`;
      const tmpWav = FileSystem.cacheDirectory + `la_${Date.now()}.wav`;

      await FileSystem.writeAsStringAsync(tmpPcm, pcmBase64, {
        encoding: FileSystem.EncodingType.Base64,
      });

      // Read raw bytes to know the size for the WAV header
      const info = await FileSystem.getInfoAsync(tmpPcm);
      const dataSize = (info as any).size ?? 0;

      // Build WAV header (44 bytes) as base64
      const wavHeader = buildWavHeader(dataSize, 24000, 1, 16);
      const headerB64 = uint8ArrayToBase64(wavHeader);

      // Concatenate header + PCM in base64 by decoding and re-encoding
      // On web: use fetch/Blob; on native: write header then append
      const fullWavB64 = concatBase64(headerB64, pcmBase64);
      await FileSystem.writeAsStringAsync(tmpWav, fullWavB64, {
        encoding: FileSystem.EncodingType.Base64,
      });

      // Play the WAV
      const { sound } = await Audio.Sound.createAsync(
        { uri: tmpWav },
        { shouldPlay: true, volume: 1.0 }
      );
      currentSound.current = sound;

      await new Promise<void>((resolve) => {
        sound.setOnPlaybackStatusUpdate((status) => {
          if (status.isLoaded && status.didJustFinish) resolve();
        });
      });

      await sound.unloadAsync();
      currentSound.current = null;
      await FileSystem.deleteAsync(tmpPcm, { idempotent: true });
      await FileSystem.deleteAsync(tmpWav, { idempotent: true });

    } catch (err) {
      console.warn('[useLiveAssist] audio playback error:', err);
    }

    isPlaying.current = false;
    drainAudio();  // play next chunk
  }, []);

  // ── Send helpers ───────────────────────────────────────────────────────────
  const addEntry = (role: TranscriptEntry['role'], content: string, isAlert = false) => {
    setTranscript(prev => [
      ...prev,
      { id: `${Date.now()}-${Math.random()}`, role, content, isAlert, timestamp: Date.now() },
    ].slice(-80));
  };

  const send = useCallback((payload: object) => {
    if (wsRef.current?.readyState === WebSocket.OPEN)
      wsRef.current.send(JSON.stringify(payload));
  }, []);

  /** Pass the base64 JPEG from expo-camera's takePictureAsync / frame callback */
  const sendVideoFrame = useCallback((b64jpeg: string) => {
    const now = Date.now();
    if (now - lastFrameTs.current < FRAME_INTERVAL_MS) return;
    lastFrameTs.current = now;
    send({ type: 'video_frame', data: b64jpeg });
  }, [send]);

  const sendAudioChunk = useCallback((b64pcm: string) => {
    send({ type: 'audio_chunk', data: b64pcm });
  }, [send]);

  const sendText = useCallback((text: string) => {
    send({ type: 'text', content: text });
    addEntry('user', text);
  }, [send]);

  const initSession = useCallback((task: string, product: string, totalSteps: number) => {
    send({ type: 'init', task, product, total_steps: totalSteps });
  }, [send]);

  const setStep = useCallback((step: number) => {
    send({ type: 'set_step', step });
  }, [send]);

  const dismissAlert = useCallback(() => setActiveAlert(null), []);

  return {
    connStatus, sessionState, report, captures,
    transcript, activeAlert, agentSpeaking,
    sendVideoFrame, sendAudioChunk, sendText,
    initSession, setStep, dismissAlert,
  };
}

// ─── WAV header builder ───────────────────────────────────────────────────────
function buildWavHeader(dataSize: number, sampleRate: number, channels: number, bitDepth: number): Uint8Array {
  const header = new ArrayBuffer(44);
  const view   = new DataView(header);
  const byteRate = sampleRate * channels * (bitDepth / 8);
  const blockAlign = channels * (bitDepth / 8);

  const writeStr = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
  };

  writeStr(0,  'RIFF');
  view.setUint32(4,  36 + dataSize, true);
  writeStr(8,  'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16,          true);   // PCM chunk size
  view.setUint16(20, 1,           true);   // PCM format
  view.setUint16(22, channels,    true);
  view.setUint32(24, sampleRate,  true);
  view.setUint32(28, byteRate,    true);
  view.setUint16(32, blockAlign,  true);
  view.setUint16(34, bitDepth,    true);
  writeStr(36, 'data');
  view.setUint32(40, dataSize,    true);

  return new Uint8Array(header);
}

function uint8ArrayToBase64(bytes: Uint8Array): string {
  let binary = '';
  for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
  return btoa(binary);
}

function concatBase64(a: string, b: string): string {
  // Decode both, concatenate, re-encode
  const decodeB64 = (s: string) => {
    const bin = atob(s);
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
    return arr;
  };
  const aBytes = decodeB64(a);
  const bBytes = decodeB64(b);
  const merged = new Uint8Array(aBytes.length + bBytes.length);
  merged.set(aBytes, 0);
  merged.set(bBytes, aBytes.length);
  return uint8ArrayToBase64(merged);
}
