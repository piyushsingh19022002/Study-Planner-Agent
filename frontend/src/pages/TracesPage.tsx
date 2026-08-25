import React from 'react';
import { Activity, Search } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';

export const TracesPage: React.FC = () => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Search & Filter Header */}
      <Card>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flex: 1, minWidth: '240px' }}>
            <div style={{ position: 'relative', width: '100%', maxWidth: '360px' }}>
              <Search
                size={16}
                style={{
                  position: 'absolute',
                  left: '0.75rem',
                  top: '50%',
                  transform: 'translateY(-50)',
                  color: 'var(--text-muted)',
                }}
              />
              <input
                type="text"
                disabled
                placeholder="Search trace by Trace ID..."
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem 0.5rem 2.25rem',
                  backgroundColor: 'var(--bg-input)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  color: 'var(--text-primary)',
                  fontSize: '0.875rem',
                  outline: 'none',
                  opacity: 0.65,
                }}
              />
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <Badge variant="primary" dot>Live Tracing</Badge>
            <Badge variant="neutral">Excludes Hidden Prompts</Badge>
          </div>
        </div>
      </Card>

      {/* Execution Timeline Container */}
      <Card
        title="Agent Execution Inspector"
        subtitle="Step-by-step audit logs showing tool calls, inputs, outputs, and safety checks"
        icon={<Activity size={18} />}
      >
        <EmptyState
          icon={Activity}
          title="No execution traces selected"
          description="Send a message in AI Agent Chat to generate an execution trace. Every agent reasoning step and tool invocation will be visible here."
        />
      </Card>
    </div>
  );
};
