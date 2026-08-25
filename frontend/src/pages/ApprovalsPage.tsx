import React from 'react';
import { ShieldAlert, ShieldCheck } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';

export const ApprovalsPage: React.FC = () => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Human-in-the-Loop Info Card */}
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
            backgroundColor: 'var(--color-warning-bg)',
            color: 'var(--color-warning)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <ShieldAlert size={22} />
        </div>
        <div>
          <h3 style={{ margin: '0 0 0.25rem 0' }}>Human-in-the-Loop Approval Workflow</h3>
          <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
            To prevent unexpected schedule disruptions, the autonomous agent pauses execution whenever you request impactful changes (e.g. moving existing sessions or cancelling high-priority study blocks). Pending proposals appear here for confirmation.
          </p>
        </div>
      </div>

      {/* Pending Approvals Section */}
      <Card
        title="Pending Approval Requests"
        subtitle="Awaiting your explicit confirmation before executing modifications"
        action={<Badge variant="success">0 Actions Pending</Badge>}
      >
        <EmptyState
          icon={ShieldCheck}
          title="No pending approvals"
          description="All proposed schedule actions have been processed or executed. When the agent identifies a schedule conflict requiring confirmation, it will notify you here."
        />
      </Card>
    </div>
  );
};
