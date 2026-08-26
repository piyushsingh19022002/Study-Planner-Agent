import React from 'react';
import { Link } from 'react-router-dom';
import { Bot, Calendar, CheckSquare, ShieldAlert, ArrowRight } from 'lucide-react';
import { Card } from '../common/Card';

export const QuickActionsCard: React.FC = () => {
  const actions = [
    {
      title: 'Ask AI Agent',
      desc: 'Natural language chat planning',
      path: '/chat',
      icon: <Bot size={18} />,
      color: 'var(--color-primary-400)',
      bg: 'var(--color-primary-50)',
    },
    {
      title: 'View Schedule',
      desc: 'Day-by-day timetable',
      path: '/schedule',
      icon: <Calendar size={18} />,
      color: 'var(--color-info)',
      bg: 'var(--color-info-bg)',
    },
    {
      title: 'Manage Tasks',
      desc: 'Add & organize tasks',
      path: '/tasks',
      icon: <CheckSquare size={18} />,
      color: 'var(--color-success)',
      bg: 'var(--color-success-bg)',
    },
    {
      title: 'Review Approvals',
      desc: 'Confirm proposed plan changes',
      path: '/approvals',
      icon: <ShieldAlert size={18} />,
      color: 'var(--color-warning)',
      bg: 'var(--color-warning-bg)',
    },
  ];

  return (
    <Card title="Quick Navigation" subtitle="Jump directly to study tools">
      <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '0.6rem', marginTop: 'var(--space-2)' }}>
        {actions.map((act, index) => (
          <Link
            key={index}
            to={act.path}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0.75rem var(--space-4)',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-color)',
              transition: 'all var(--transition-fast)',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.borderColor = 'var(--color-primary-400)';
              e.currentTarget.style.transform = 'translateX(2px)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.borderColor = 'var(--border-color)';
              e.currentTarget.style.transform = 'translateX(0)';
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <div
                style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: act.bg,
                  color: act.color,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                {act.icon}
              </div>
              <div>
                <span style={{ fontWeight: 600, fontSize: '0.875rem', color: 'var(--text-primary)' }}>
                  {act.title}
                </span>
                <p style={{ margin: 0, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  {act.desc}
                </p>
              </div>
            </div>

            <ArrowRight size={15} style={{ color: 'var(--text-muted)' }} />
          </Link>
        ))}
      </div>
    </Card>
  );
};
