import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert, ArrowRight } from 'lucide-react';
import { Button } from '../common/Button';

interface PendingApprovalsAlertProps {
  count: number;
}

export const PendingApprovalsAlert: React.FC<PendingApprovalsAlertProps> = ({ count }) => {
  if (count <= 0) return null;

  return (
    <div
      style={{
        borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--color-warning-border)',
        backgroundColor: 'rgba(245, 158, 11, 0.08)',
        padding: 'var(--space-4) var(--space-6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 'var(--space-4)',
        animation: 'fadeIn var(--transition-normal) forwards',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
        <div
          style={{
            width: '36px',
            height: '36px',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'rgba(245, 158, 11, 0.2)',
            color: 'var(--color-warning)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <ShieldAlert size={20} />
        </div>
        <div>
          <h4 style={{ margin: 0, fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            {count === 1 ? '1 schedule change requires your confirmation' : `${count} schedule changes require your confirmation`}
          </h4>
          <p style={{ margin: '0.1rem 0 0 0', fontSize: '0.825rem', color: 'var(--text-secondary)' }}>
            The AI agent proposed schedule modifications to prevent clashes. Please confirm or reject them.
          </p>
        </div>
      </div>

      <Link to="/approvals">
        <Button variant="primary" size="sm" icon={<ArrowRight size={14} />}>
          Review Approvals
        </Button>
      </Link>
    </div>
  );
};
