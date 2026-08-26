import React, { useState } from 'react';
import { Layers } from 'lucide-react';
import type { TraceEventDetail } from '../../types';
import { TraceStepItem } from './TraceStepItem';
import { Card } from '../common/Card';

interface TraceTimelineProps {
  events: TraceEventDetail[];
}

export const TraceTimeline: React.FC<TraceTimelineProps> = ({ events }) => {
  const [filter, setFilter] = useState<'all' | 'success' | 'failed'>('all');

  const failedEvents = events.filter((e) => !!e.error);
  const successEvents = events.filter((e) => !e.error);

  const displayedEvents =
    filter === 'failed' ? failedEvents : filter === 'success' ? successEvents : events;

  return (
    <Card
      title="Execution Steps Timeline"
      subtitle="Audit of tool calls, inputs, outputs, and deterministic scheduler events"
      icon={<Layers size={18} />}
      action={
        <div style={{ display: 'flex', gap: '0.4rem' }}>
          <button
            type="button"
            onClick={() => setFilter('all')}
            style={{
              padding: '0.25rem 0.6rem',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.75rem',
              fontWeight: 600,
              border: '1px solid var(--border-color)',
              backgroundColor: filter === 'all' ? 'var(--color-primary-600)' : 'var(--bg-surface)',
              color: filter === 'all' ? '#ffffff' : 'var(--text-secondary)',
              cursor: 'pointer',
            }}
          >
            All ({events.length})
          </button>
          <button
            type="button"
            onClick={() => setFilter('success')}
            style={{
              padding: '0.25rem 0.6rem',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.75rem',
              fontWeight: 600,
              border: '1px solid var(--border-color)',
              backgroundColor: filter === 'success' ? 'var(--color-primary-600)' : 'var(--bg-surface)',
              color: filter === 'success' ? '#ffffff' : 'var(--text-secondary)',
              cursor: 'pointer',
            }}
          >
            Success ({successEvents.length})
          </button>
          {failedEvents.length > 0 && (
            <button
              type="button"
              onClick={() => setFilter('failed')}
              style={{
                padding: '0.25rem 0.6rem',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.75rem',
                fontWeight: 600,
                border: '1px solid var(--border-color)',
                backgroundColor: filter === 'failed' ? 'var(--color-danger)' : 'var(--bg-surface)',
                color: filter === 'failed' ? '#ffffff' : 'var(--color-danger)',
                cursor: 'pointer',
              }}
            >
              Failed ({failedEvents.length})
            </button>
          )}
        </div>
      }
    >
      {displayedEvents.length === 0 ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.875rem' }}>
          No steps match the selected filter.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: 'var(--space-2)' }}>
          {displayedEvents.map((step, index) => (
            <TraceStepItem
              key={`${step.step}-${step.event}-${index}`}
              step={step}
              defaultExpanded={index === 0 || !!step.error}
            />
          ))}
        </div>
      )}
    </Card>
  );
};
