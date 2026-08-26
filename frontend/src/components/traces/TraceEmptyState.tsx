import React from 'react';
import { Link } from 'react-router-dom';
import { Activity, Bot, ShieldCheck } from 'lucide-react';
import { Card } from '../common/Card';
import { Button } from '../common/Button';

interface TraceEmptyStateProps {
  onSampleSelect?: (sampleId: string) => void;
}

export const TraceEmptyState: React.FC<TraceEmptyStateProps> = () => {
  return (
    <Card>
      <div
        style={{
          padding: 'var(--space-8) var(--space-4)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          gap: 'var(--space-4)',
          maxWidth: '560px',
          margin: '0 auto',
        }}
      >
        <div
          style={{
            width: '56px',
            height: '56px',
            borderRadius: 'var(--radius-full)',
            backgroundColor: 'var(--color-primary-50)',
            color: 'var(--color-primary-600)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: 'var(--shadow-glow)',
          }}
        >
          <Activity size={28} />
        </div>

        <div>
          <h3 style={{ fontSize: '1.25rem', fontWeight: 700, margin: '0 0 0.5rem 0' }}>
            No Execution Trace Selected
          </h3>
          <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
            Enter a <strong>Trace ID</strong> above to inspect agent tool arguments, deterministic scheduler events, and safety policies. Alternatively, send a prompt in AI Chat to generate a fresh trace.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem', flexWrap: 'wrap', justifyContent: 'center' }}>
          <Link to="/chat">
            <Button variant="primary" icon={<Bot size={16} />}>
              Open AI Chat
            </Button>
          </Link>
        </div>

        <div
          style={{
            marginTop: '1rem',
            padding: 'var(--space-3) var(--space-4)',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-color)',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            fontSize: '0.8rem',
            color: 'var(--text-muted)',
          }}
        >
          <ShieldCheck size={16} style={{ color: 'var(--color-success)', flexShrink: 0 }} />
          <span>Traces audit structured tool calls without exposing private system prompts or keys.</span>
        </div>
      </div>
    </Card>
  );
};
