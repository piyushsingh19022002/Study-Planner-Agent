import React, { useState } from 'react';
import {
  ChevronDown,
  ChevronRight,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Terminal,
  Code,
  Copy,
  Check,
  ShieldAlert,
} from 'lucide-react';
import type { TraceEventDetail } from '../../types';
import { Badge } from '../common/Badge';

interface TraceStepItemProps {
  step: TraceEventDetail;
  defaultExpanded?: boolean;
}

export const TraceStepItem: React.FC<TraceStepItemProps> = ({
  step,
  defaultExpanded = false,
}) => {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded || !!step.error);
  const [copiedSection, setCopiedSection] = useState<string | null>(null);

  const hasError = !!step.error;
  const isApproval = step.event === 'approval_requested' || step.tool === 'request_approval';

  const getStepIcon = () => {
    if (hasError) return <XCircle size={18} style={{ color: 'var(--color-danger)' }} />;
    if (isApproval) return <ShieldAlert size={18} style={{ color: 'var(--color-warning)' }} />;
    return <CheckCircle2 size={18} style={{ color: 'var(--color-success)' }} />;
  };

  const getStatusBadge = () => {
    if (hasError) return <Badge variant="danger">FAILED</Badge>;
    if (isApproval) return <Badge variant="warning">APPROVAL REQUIRED</Badge>;
    if (step.status) return <Badge variant="success">{step.status.toUpperCase()}</Badge>;
    return <Badge variant="success">SUCCESS</Badge>;
  };

  // Sanitize arguments to redact sensitive fields
  const sanitizeData = (data: any): any => {
    if (!data || typeof data !== 'object') return data;
    if (Array.isArray(data)) return data.map(sanitizeData);

    const sensitiveKeys = ['api_key', 'token', 'password', 'secret', 'auth', 'authorization'];
    const sanitized: Record<string, any> = {};
    for (const [k, v] of Object.entries(data)) {
      if (sensitiveKeys.some((sk) => k.toLowerCase().includes(sk))) {
        sanitized[k] = '********';
      } else if (typeof v === 'object' && v !== null) {
        sanitized[k] = sanitizeData(v);
      } else {
        sanitized[k] = v;
      }
    }
    return sanitized;
  };

  const handleCopy = (text: string, section: string) => {
    navigator.clipboard.writeText(text);
    setCopiedSection(section);
    setTimeout(() => setCopiedSection(null), 2000);
  };

  const sanitizedArgs = step.arguments ? sanitizeData(step.arguments) : null;
  const argsString = sanitizedArgs ? JSON.stringify(sanitizedArgs, null, 2) : null;

  const resultString =
    typeof step.result === 'object'
      ? JSON.stringify(step.result, null, 2)
      : step.result != null
      ? String(step.result)
      : step.response != null
      ? String(step.response)
      : null;

  return (
    <div
      style={{
        borderRadius: 'var(--radius-lg)',
        border: hasError
          ? '1px solid var(--color-danger-border)'
          : isApproval
          ? '1px solid var(--color-warning-border)'
          : '1px solid var(--border-color)',
        backgroundColor: 'var(--bg-card)',
        overflow: 'hidden',
        boxShadow: 'var(--shadow-sm)',
        transition: 'all var(--transition-fast)',
      }}
    >
      {/* Step Header (Clickable to Toggle) */}
      <button
        type="button"
        onClick={() => setIsExpanded(!isExpanded)}
        style={{
          width: '100%',
          padding: 'var(--space-4) var(--space-5)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 'var(--space-3)',
          background: 'none',
          border: 'none',
          cursor: 'pointer',
          textAlign: 'left',
          backgroundColor: isExpanded ? 'var(--bg-surface)' : 'transparent',
          transition: 'background-color var(--transition-fast)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {isExpanded ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
          {getStepIcon()}
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                STEP #{step.step || 1}
              </span>
              <span style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>
                {step.tool || step.event}
              </span>
            </div>
            {step.timestamp && (
              <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>
                {new Date(step.timestamp).toLocaleTimeString()}
              </span>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          {getStatusBadge()}
        </div>
      </button>

      {/* Expanded Step Body */}
      {isExpanded && (
        <div
          style={{
            padding: 'var(--space-4) var(--space-5)',
            borderTop: '1px solid var(--border-color)',
            display: 'flex',
            flexDirection: 'column',
            gap: 'var(--space-4)',
            backgroundColor: 'var(--bg-card)',
          }}
        >
          {/* Error Banner */}
          {hasError && (
            <div
              style={{
                padding: 'var(--space-3) var(--space-4)',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-danger-bg)',
                border: '1px solid var(--color-danger-border)',
                color: 'var(--color-danger)',
                fontSize: '0.85rem',
                display: 'flex',
                alignItems: 'flex-start',
                gap: '0.5rem',
              }}
            >
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
              <div>
                <strong>Execution Error:</strong>
                <pre
                  style={{
                    margin: '0.25rem 0 0 0',
                    fontFamily: 'var(--font-mono)',
                    whiteSpace: 'pre-wrap',
                    wordBreak: 'break-word',
                  }}
                >
                  {step.error}
                </pre>
              </div>
            </div>
          )}

          {/* Tool Arguments */}
          {argsString && (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                  <Code size={14} style={{ color: 'var(--color-primary-400)' }} />
                  <span>Arguments (Sanitized)</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleCopy(argsString, 'args')}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: copiedSection === 'args' ? 'var(--color-success)' : 'var(--text-muted)',
                    cursor: 'pointer',
                    fontSize: '0.75rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.25rem',
                  }}
                >
                  {copiedSection === 'args' ? <Check size={12} /> : <Copy size={12} />}
                  <span>{copiedSection === 'args' ? 'Copied' : 'Copy'}</span>
                </button>
              </div>

              <pre
                style={{
                  margin: 0,
                  padding: 'var(--space-3) var(--space-4)',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--bg-app)',
                  border: '1px solid var(--border-color)',
                  color: 'var(--text-primary)',
                  fontSize: '0.8rem',
                  fontFamily: 'var(--font-mono)',
                  overflowX: 'auto',
                  lineHeight: 1.45,
                }}
              >
                <code>{argsString}</code>
              </pre>
            </div>
          )}

          {/* Observation / Result */}
          {resultString && (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                  <Terminal size={14} style={{ color: 'var(--color-success)' }} />
                  <span>Observation / Result</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleCopy(resultString, 'result')}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: copiedSection === 'result' ? 'var(--color-success)' : 'var(--text-muted)',
                    cursor: 'pointer',
                    fontSize: '0.75rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.25rem',
                  }}
                >
                  {copiedSection === 'result' ? <Check size={12} /> : <Copy size={12} />}
                  <span>{copiedSection === 'result' ? 'Copied' : 'Copy'}</span>
                </button>
              </div>

              <pre
                style={{
                  margin: 0,
                  padding: 'var(--space-3) var(--space-4)',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--bg-app)',
                  border: '1px solid var(--border-color)',
                  color: 'var(--text-primary)',
                  fontSize: '0.8rem',
                  fontFamily: 'var(--font-mono)',
                  overflowX: 'auto',
                  lineHeight: 1.45,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                }}
              >
                <code>{resultString}</code>
              </pre>
            </div>
          )}

          {/* Approval Details if present */}
          {step.reason && (
            <div style={{ fontSize: '0.825rem', color: 'var(--text-secondary)' }}>
              <strong>Reason:</strong> {step.reason}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
