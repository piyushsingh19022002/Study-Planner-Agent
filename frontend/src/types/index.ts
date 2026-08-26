/**
 * Shared TypeScript type definitions matching the Study Planner Agent REST API (Commit 19 & 21).
 */

export type TaskPriority = 'high' | 'medium' | 'low';
export type TaskStatus = 'pending' | 'in_progress' | 'completed';

export interface TaskDetail {
  id: string;
  name: string;
  due: string; // YYYY-MM-DD
  estimated_hours: number;
  priority: TaskPriority;
  status: TaskStatus;
}

export interface TaskCreateRequest {
  name: string;
  due: string;
  estimated_hours: number;
  priority?: TaskPriority;
}

export interface TasksListResponse {
  success: boolean;
  tasks: TaskDetail[];
  total: number;
}

export interface SessionDetail {
  task_id: string;
  task_name: string;
  date: string; // YYYY-MM-DD
  hours: number;
  priority: string;
}

export interface ScheduleResponse {
  success: boolean;
  date?: string;
  feasible: boolean;
  sessions: SessionDetail[];
  warnings: string[];
}

export type ApprovalStatus =
  | 'pending'
  | 'approved'
  | 'rejected'
  | 'expired'
  | 'executed'
  | 'failed';

export interface ApprovalDetail {
  approval_id: string;
  action_type: string;
  status: ApprovalStatus;
  reason: string;
  proposed_action: Record<string, any>;
  created_at: string;
  expires_at?: string | null;
  requested_by: string;
  metadata: Record<string, any>;
}

export interface ApprovalsListResponse {
  success: boolean;
  approvals: ApprovalDetail[];
  total: number;
}

export interface ApprovalActionResponse {
  success: boolean;
  message: string;
  approval?: ApprovalDetail | null;
}

export interface AgentChatRequest {
  message: string;
  conversation_id?: string;
}

export type AgentExecutionStatus =
  | 'completed'
  | 'waiting_for_approval'
  | 'no_progress'
  | 'max_steps_exceeded'
  | 'error';

export interface AgentChatResponse {
  success: boolean;
  response: string;
  status: AgentExecutionStatus;
  conversation_id: string;
  trace_id?: string | null;
  pending_approval?: ApprovalDetail | null;
}

export interface TraceEventDetail {
  event: string;
  step: number;
  timestamp: string;
  tool?: string | null;
  arguments?: Record<string, any> | null;
  result?: any;
  error?: string | null;
  response?: string | null;
  status?: string | null;
  reason?: string | null;
  details?: Record<string, any> | null;
}

export interface TraceResponse {
  success: boolean;
  trace_id: string;
  execution_id: string;
  conversation_id?: string | null;
  user_input: string;
  status: string;
  total_steps: number;
  start_time: string;
  end_time?: string | null;
  events: TraceEventDetail[];
}

export interface MemoryItem {
  key: string;
  value: string;
  created_at?: string | null;
}

export interface MemoryListResponse {
  success: boolean;
  memories: MemoryItem[];
  total: number;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: Record<string, any>;
}

export interface ApiErrorResponse {
  success: boolean;
  error: ApiErrorDetail;
}

export interface HealthResponse {
  status: string;
  service: string;
}

// Frontend Chat Models
export type MessageRole = 'user' | 'assistant' | 'system';

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  timestamp: string;
  status?: AgentExecutionStatus;
  traceId?: string | null;
  pendingApproval?: ApprovalDetail | null;
  isError?: boolean;
}
