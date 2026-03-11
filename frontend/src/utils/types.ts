// frontend/src/utils/types.ts

export type AlertSeverity = 'high' | 'medium' | 'low';
export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error';

export interface SessionState {
  session_id: string;
  task_description: string;
  product_name: string;
  current_step: number;
  total_steps: number;
  progress_pct: number;
  active_hazards: string[];
  alert_count: number;
  power_isolated: boolean;
  captures_count: number;
  captures: Capture[];
  frame_count: number;
  report: TechnicalReport | null;
  started_at: string;
}

export interface Capture {
  filename: string;
  label: string;
  step: number;
  ts: string;
  url?: string;
}

export interface AlertMessage {
  severity: AlertSeverity;
  content: string;
  timestamp: string;
}

export interface TechnicalReport {
  generated_at: string;
  session_id: string;
  overall_status: 'completed' | 'completed_with_issues' | 'incomplete' | 'aborted';
  steps_completed: number;
  summary: string;
  hazards: string[];
  captures: Capture[];
  frames_analysed: number;
  alert_count: number;
}

export interface TranscriptEntry {
  id: string;
  role: 'agent' | 'user' | 'system';
  content: string;
  isAlert?: boolean;
  timestamp: number;
}
