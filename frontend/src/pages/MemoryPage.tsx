import React from 'react';
import { Brain, Bookmark, Sliders } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';

export const MemoryPage: React.FC = () => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Overview Banner */}
      <div
        style={{
          borderRadius: 'var(--radius-lg)',
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-color)',
          padding: 'var(--space-6)',
          display: 'flex',
          alignItems: 'flex-start',
          gap: '1rem',
        }}
      >
        <div
          style={{
            width: '42px',
            height: '42px',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--color-primary-50)',
            color: 'var(--color-primary-600)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <Brain size={22} />
        </div>
        <div>
          <h3 style={{ margin: '0 0 0.25rem 0' }}>Persistent Agent Memory & Preferences</h3>
          <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
            The Study Planner Agent remembers your study habits, preferred hours, daily limits, and constraints across sessions so you don't have to repeat yourself.
          </p>
        </div>
      </div>

      {/* Grid: Preferences vs Saved Memories */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))',
          gap: 'var(--space-6)',
        }}
      >
        <Card
          title="Active Preferences"
          subtitle="Key constraints recognized during planning"
          icon={<Sliders size={18} />}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: 'var(--space-2)' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0.75rem',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-color)',
              }}
            >
              <div>
                <span style={{ fontWeight: 600, fontSize: '0.875rem' }}>Default Daily Limit</span>
                <p style={{ margin: 0, fontSize: '0.775rem', color: 'var(--text-muted)' }}>Configured study hours</p>
              </div>
              <Badge variant="primary">6.0 Hours</Badge>
            </div>

            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0.75rem',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-color)',
              }}
            >
              <div>
                <span style={{ fontWeight: 600, fontSize: '0.875rem' }}>Scheduler Mode</span>
                <p style={{ margin: 0, fontSize: '0.775rem', color: 'var(--text-muted)' }}>Conflict resolution engine</p>
              </div>
              <Badge variant="success">Deterministic</Badge>
            </div>
          </div>
        </Card>

        <Card
          title="Saved User Memories"
          subtitle="Persistent key-value memory store"
          icon={<Bookmark size={18} />}
        >
          <EmptyState
            icon={Brain}
            title="No custom memories stored yet"
            description="When you tell the AI agent statements like 'I prefer studying DSA in the morning', it saves them to memory and displays them here."
          />
        </Card>
      </div>
    </div>
  );
};
