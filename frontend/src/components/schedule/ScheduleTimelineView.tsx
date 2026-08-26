import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Clock, AlertTriangle, Calendar } from 'lucide-react';
import type { SessionDetail } from '../../types';
import { Card } from '../common/Card';
import { Badge } from '../common/Badge';
import { EmptyState } from '../common/EmptyState';

interface ScheduleTimelineViewProps {
  sessions: SessionDetail[];
  warnings: string[];
  isLoading?: boolean;
}

export const ScheduleTimelineView: React.FC<ScheduleTimelineViewProps> = ({
  sessions,
  warnings,
  isLoading = false,
}) => {
  const navigate = useNavigate();
  const getPriorityVariant = (priority: string) => {
    switch (priority.toLowerCase()) {
      case 'high':
        return 'danger';
      case 'medium':
        return 'warning';
      case 'low':
        return 'neutral';
      default:
        return 'primary';
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
      {/* Warnings Banner if scheduler returned issues */}
      {warnings.length > 0 && (
        <div
          style={{
            padding: 'var(--space-4) var(--space-5)',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'rgba(245, 158, 11, 0.08)',
            border: '1px solid var(--color-warning-border)',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.75rem',
            color: 'var(--text-primary)',
          }}
        >
          <AlertTriangle size={20} style={{ color: 'var(--color-warning)', flexShrink: 0, marginTop: '2px' }} />
          <div>
            <span style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--color-warning)' }}>
              Scheduler Capacity Warning
            </span>
            <ul style={{ margin: '0.25rem 0 0 1rem', padding: 0, fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
              {warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Main Schedule Container */}
      <Card
        title="Deterministic Study Timetable"
        subtitle="Chronological study sessions calculated from active task memory and constraints"
      >
        {isLoading ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', padding: '1rem 0' }}>
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                style={{
                  height: '68px',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--bg-surface)',
                  opacity: 0.6,
                }}
              />
            ))}
          </div>
        ) : sessions.length === 0 ? (
          <EmptyState
            icon={Calendar}
            title="No study sessions scheduled for this date"
            description="The scheduler allocates study blocks automatically based on your active tasks and priority limits. Ask the AI Agent in Chat to plan your timetable."
            actionText="Plan with AI Agent"
            onAction={() => navigate('/chat')}
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: 'var(--space-2)' }}>
            {sessions.map((session, index) => (
              <div
                key={`${session.task_id}-${index}`}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: 'var(--space-3)',
                  padding: 'var(--space-4) var(--space-5)',
                  borderRadius: 'var(--radius-lg)',
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-color)',
                  boxShadow: 'var(--shadow-sm)',
                  transition: 'all var(--transition-fast)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                  <div
                    style={{
                      width: '42px',
                      height: '42px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'var(--bg-card)',
                      border: '1px solid var(--border-color)',
                      color: 'var(--color-primary-400)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontWeight: 800,
                      fontSize: '0.9rem',
                      fontFamily: 'var(--font-mono)',
                    }}
                  >
                    #{index + 1}
                  </div>

                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontWeight: 700, fontSize: '1rem', color: 'var(--text-primary)' }}>
                        {session.task_name}
                      </span>
                    </div>

                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.75rem',
                        marginTop: '0.2rem',
                        fontSize: '0.825rem',
                        color: 'var(--text-muted)',
                      }}
                    >
                      <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                        <Clock size={14} />
                        {session.hours} {session.hours === 1 ? 'hour' : 'hours'}
                      </span>
                      <span>•</span>
                      <span>Date: {session.date}</span>
                    </div>
                  </div>
                </div>

                <Badge variant={getPriorityVariant(session.priority)}>
                  {session.priority.toUpperCase()}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};
