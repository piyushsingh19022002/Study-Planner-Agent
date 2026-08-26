import React, { useState } from 'react';
import { Activity, Copy, Check, AlertTriangle, MessageSquare } from 'lucide-react';
import type { TraceResponse } from '../../types';
import { Card } from '../common/Card';
import { Badge } from '../common/Badge';

interface TraceSummaryCardProps {
  trace: TraceResponse;
}

export const TraceSummaryCard: React.FC<TraceSummaryCardProps> = ({ trace }) => {
  const [copied, setCopied] = useState(false);

  const handleCopyTraceId = () => {
    navigator.clipboard.writeText(trace.trace_id);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const getStatusBadge = (status: string) => {
    const s = status.toLowerCase();
    if (s === 'completed') return <Badge variant="success" dot>COMPLETED</Badge>;
    if (s === 'waiting_for_approval') return <Badge variant="warning" dot>WAITING FOR APPROVAL</Badge>;
    if (s === 'max_steps_exceeded') return <Badge variant="danger" dot>MAX STEPS EXCEEDED</Badge>;
    if (s === 'failed' || s === 'error') return <Badge variant="danger" dot>FAILED</Badge>;
    if (s === 'running') return <Badge variant="primary" dot>RUNNING</Badge>;
    return <Badge variant="neutral">{status.toUpperCase()}</Badge>;
  };

  // Calculate duration if timestamps exist
  let durationStr: string | null = null;
  if (trace.start_time && trace.end_time) {
    try {
      const start = new Date(trace.start_time).getTime();
      const end = new Date(trace.end_time).getTime();
      const diffMs = end - start;
      if (diffMs >= 0) {
        durationStr = diffMs < 1000 ? `${diffMs}ms` : `${(diffMs / 1000).toFixed(2)}s`;
      }
    } catch {
      // Ignore timestamp parsing errors
    }
  }

  const isMaxSteps = trace.status.toLowerCase() === 'max_steps_exceeded';
  const isFailed = trace.status.toLowerCase() === 'failed' || trace.status.toLowerCase() === 'error';

  return (
    <Card>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
        {/* Top Bar: Trace ID & Status Badge */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 'var(--space-3)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-primary-50)',
                color: 'var(--color-primary-600)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Activity size={18} />
            </div>

            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span style={{ fontSize: '0.95rem', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>
                  {trace.trace_id}
                </span>
                <button
                  type="button"
                  onClick={handleCopyTraceId}
                  title="Copy Trace ID"
                  style={{
                    background: 'none',
                    border: 'none',
                    color: copied ? 'var(--color-success)' : 'var(--text-muted)',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    padding: '2px',
                  }}
                >
                  {copied ? <Check size={14} /> : <Copy size={14} />}
                </button>
              </div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Execution ID: {trace.execution_id || trace.trace_id}
              </span>
            </div>
          </div>

          <div>{getStatusBadge(trace.status)}</div>
        </div>

        {/* Max Steps Exceeded Warning Banner */}
        {isMaxSteps && (
          <div
            style={{
              padding: 'var(--space-3) var(--space-4)',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'rgba(239, 68, 68, 0.08)',
              border: '1px solid var(--color-danger-border)',
              color: 'var(--color-danger)',
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.6rem',
              fontSize: '0.85rem',
            }}
          >
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>
              <strong style={{ display: 'block', marginBottom: '0.1rem' }}>
                Loop Limit Safety Triggered (MAX_STEPS_EXCEEDED)
              </strong>
              <span>
                The Agent reached the maximum execution step limit ({trace.total_steps} steps) and stopped to prevent an infinite loop.
              </span>
            </div>
          </div>
        )}

        {/* Failed Execution Warning Banner */}
        {isFailed && (
          <div
            style={{
              padding: 'var(--space-3) var(--space-4)',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'rgba(239, 68, 68, 0.08)',
              border: '1px solid var(--color-danger-border)',
              color: 'var(--color-danger)',
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.6rem',
              fontSize: '0.85rem',
            }}
          >
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>
              <strong style={{ display: 'block', marginBottom: '0.1rem' }}>
                Agent Execution Error
              </strong>
              <span>
                An unhandled error occurred during tool execution. Inspect the failed step below for error diagnostics.
              </span>
            </div>
          </div>
        )}

        {/* User Input Prompt Display */}
        {trace.user_input && (
          <div
            style={{
              padding: 'var(--space-3) var(--space-4)',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-color)',
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.6rem',
            }}
          >
            <MessageSquare size={16} style={{ color: 'var(--color-primary-400)', flexShrink: 0, marginTop: '3px' }} />
            <div style={{ fontSize: '0.85rem' }}>
              <span style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>User Prompt: </span>
              <span style={{ color: 'var(--text-primary)' }}>"{trace.user_input}"</span>
            </div>
          </div>
        )}

        {/* Metrics Grid */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
            gap: 'var(--space-3)',
            paddingTop: 'var(--space-2)',
            borderTop: '1px solid var(--border-color)',
          }}
        >
          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Total Steps</span>
            <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              {trace.total_steps}
            </div>
          </div>

          {durationStr && (
            <div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Duration</span>
              <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                {durationStr}
              </div>
            </div>
          )}

          {trace.start_time && (
            <div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Started At</span>
              <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                {new Date(trace.start_time).toLocaleTimeString()}
              </div>
            </div>
          )}

          {trace.conversation_id && (
            <div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Session ID</span>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                {trace.conversation_id.slice(0, 8)}...
              </div>
            </div>
          )}
        </div>
      </div>
    </Card>
  );
};
