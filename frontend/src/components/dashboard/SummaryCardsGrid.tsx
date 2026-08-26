import React from 'react';
import { Clock, Calendar, CheckSquare, ShieldAlert } from 'lucide-react';
import { Card } from '../common/Card';
import { Badge } from '../common/Badge';

interface SummaryCardsGridProps {
  studyHours: number;
  sessionsCount: number;
  tasksCount: number;
  approvalsCount: number;
  isLoading?: boolean;
}

export const SummaryCardsGrid: React.FC<SummaryCardsGridProps> = ({
  studyHours,
  sessionsCount,
  tasksCount,
  approvalsCount,
  isLoading = false,
}) => {
  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
        gap: 'var(--space-4)',
      }}
    >
      {/* 1. Today's Study Hours */}
      <Card
        icon={<Clock size={20} />}
        title="Today's Study"
        subtitle="Calculated hours"
      >
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
          <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--text-primary)' }}>
            {isLoading ? '...' : studyHours.toFixed(1)}
          </span>
          <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>hours</span>
        </div>
      </Card>

      {/* 2. Scheduled Sessions */}
      <Card
        icon={<Calendar size={20} />}
        title="Sessions Today"
        subtitle="Scheduled study blocks"
      >
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
          <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--text-primary)' }}>
            {isLoading ? '...' : sessionsCount}
          </span>
          <Badge variant={sessionsCount > 0 ? 'primary' : 'neutral'}>
            {sessionsCount === 1 ? '1 session' : `${sessionsCount} sessions`}
          </Badge>
        </div>
      </Card>

      {/* 3. Pending Tasks */}
      <Card
        icon={<CheckSquare size={20} />}
        title="Active Tasks"
        subtitle="In planner memory"
      >
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
          <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--text-primary)' }}>
            {isLoading ? '...' : tasksCount}
          </span>
          <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>items</span>
        </div>
      </Card>

      {/* 4. Pending Approvals */}
      <Card
        icon={<ShieldAlert size={20} />}
        title="Pending Approvals"
        subtitle="Human confirmation"
      >
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
          <span
            style={{
              fontSize: '1.85rem',
              fontWeight: 800,
              color: approvalsCount > 0 ? 'var(--color-warning)' : 'var(--color-success)',
            }}
          >
            {isLoading ? '...' : approvalsCount}
          </span>
          <Badge variant={approvalsCount > 0 ? 'warning' : 'success'} dot={approvalsCount > 0}>
            {approvalsCount > 0 ? 'Action needed' : 'All clear'}
          </Badge>
        </div>
      </Card>
    </div>
  );
};
