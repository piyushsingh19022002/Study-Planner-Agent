import React from 'react';
import { ShieldAlert, RefreshCw, Sparkles, Filter } from 'lucide-react';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';

export type ApprovalFilterType = 'all' | 'reschedule' | 'other';

interface ApprovalHeaderProps {
  totalPending: number;
  currentFilter: ApprovalFilterType;
  onFilterChange: (f: ApprovalFilterType) => void;
  onRefresh: () => void;
  isLoading?: boolean;
}

export const ApprovalHeader: React.FC<ApprovalHeaderProps> = ({
  totalPending,
  currentFilter,
  onFilterChange,
  onRefresh,
  isLoading = false,
}) => {
  const filters: { id: ApprovalFilterType; label: string }[] = [
    { id: 'all', label: 'All Actions' },
    { id: 'reschedule', label: 'Reschedule Sessions' },
    { id: 'other', label: 'Other Proposals' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
      {/* Human-in-the-loop Explanation Banner */}
      <div
        style={{
          borderRadius: 'var(--radius-lg)',
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-color)',
          padding: 'var(--space-6)',
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 'var(--space-4)',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '1rem', maxWidth: '640px' }}>
          <div
            style={{
              width: '42px',
              height: '42px',
              borderRadius: 'var(--radius-md)',
              background: 'linear-gradient(135deg, var(--color-warning), var(--color-danger))',
              color: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <ShieldAlert size={22} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.2rem' }}>
              <Sparkles size={15} style={{ color: 'var(--color-warning)' }} />
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--color-warning)' }}>
                SAFETY & CONTROL LAYER
              </span>
            </div>
            <h1 style={{ margin: 0, fontSize: '1.4rem', fontWeight: 800 }}>
              Human-in-the-Loop Plan Approvals
            </h1>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: '0.25rem 0 0 0' }}>
              To prevent unexpected timetable disruption, the AI Agent pauses execution whenever you request impactful changes (e.g. moving existing sessions or overriding scheduled blocks).
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <Badge variant={totalPending > 0 ? 'warning' : 'success'}>
            {totalPending} {totalPending === 1 ? 'Action Pending' : 'Actions Pending'}
          </Badge>

          <Button
            variant="secondary"
            size="sm"
            icon={<RefreshCw size={14} style={{ animation: isLoading ? 'spin 1s linear infinite' : undefined }} />}
            onClick={onRefresh}
            disabled={isLoading}
            title="Refresh approvals"
          >
            {isLoading ? 'Updating...' : 'Refresh'}
          </Button>
        </div>
      </div>

      {/* Filter Tabs Bar */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 'var(--space-4)',
          padding: 'var(--space-3) var(--space-5)',
          backgroundColor: 'var(--bg-card)',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border-color)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Filter size={15} style={{ color: 'var(--text-muted)' }} />
          <span style={{ fontSize: '0.825rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
            Filter Proposals:
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
          {filters.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => onFilterChange(f.id)}
              style={{
                padding: '0.35rem 0.75rem',
                borderRadius: 'var(--radius-md)',
                fontSize: '0.8rem',
                fontWeight: currentFilter === f.id ? 700 : 500,
                border: '1px solid',
                borderColor: currentFilter === f.id ? 'var(--color-primary-400)' : 'var(--border-color)',
                backgroundColor: currentFilter === f.id ? 'var(--color-primary-50)' : 'var(--bg-surface)',
                color: currentFilter === f.id ? 'var(--color-primary-600)' : 'var(--text-secondary)',
                cursor: 'pointer',
                transition: 'all var(--transition-fast)',
              }}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <style>{`
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};
