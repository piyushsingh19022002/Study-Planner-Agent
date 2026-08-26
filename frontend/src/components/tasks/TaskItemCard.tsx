import React from 'react';
import { Calendar, Clock, CheckSquare } from 'lucide-react';
import type { TaskDetail } from '../../types';
import { Badge } from '../common/Badge';

interface TaskItemCardProps {
  task: TaskDetail;
}

export const TaskItemCard: React.FC<TaskItemCardProps> = ({ task }) => {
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

  const getDueLabel = (dueStr: string) => {
    try {
      const dueDate = new Date(dueStr);
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      dueDate.setHours(0, 0, 0, 0);

      const diffDays = Math.round((dueDate.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
      if (diffDays === 0) return { text: 'Due today', isUrgent: true };
      if (diffDays === 1) return { text: 'Due tomorrow', isUrgent: true };
      if (diffDays < 0) return { text: `Past due (${Math.abs(diffDays)}d ago)`, isUrgent: true };
      return { text: `Due in ${diffDays} days (${dueStr})`, isUrgent: false };
    } catch {
      return { text: dueStr, isUrgent: false };
    }
  };

  const dueInfo = getDueLabel(task.due);

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 'var(--space-3)',
        padding: 'var(--space-4) var(--space-5)',
        borderRadius: 'var(--radius-lg)',
        backgroundColor: 'var(--bg-card)',
        border: '1px solid var(--border-color)',
        boxShadow: 'var(--shadow-sm)',
        transition: 'all var(--transition-fast)',
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.borderColor = 'var(--color-primary-400)';
        e.currentTarget.style.transform = 'translateY(-1px)';
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.borderColor = 'var(--border-color)';
        e.currentTarget.style.transform = 'translateY(0)';
      }}
    >
      {/* Left Details */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
        <div
          style={{
            width: '36px',
            height: '36px',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--bg-surface)',
            color: 'var(--color-primary-400)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <CheckSquare size={18} />
        </div>

        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
              {task.name}
            </span>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '0.75rem',
              marginTop: '0.25rem',
              fontSize: '0.8rem',
              color: 'var(--text-muted)',
            }}
          >
            <span
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.3rem',
                color: dueInfo.isUrgent ? 'var(--color-warning)' : 'var(--text-secondary)',
                fontWeight: dueInfo.isUrgent ? 600 : 400,
              }}
            >
              <Calendar size={13} />
              {dueInfo.text}
            </span>

            <span>•</span>

            <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
              <Clock size={13} />
              {task.estimated_hours} hr(s)
            </span>
          </div>
        </div>
      </div>

      {/* Right Badges */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <Badge variant={getPriorityVariant(task.priority)}>
          {task.priority.toUpperCase()}
        </Badge>
        <Badge variant={task.status === 'completed' ? 'success' : 'neutral'}>
          {task.status.toUpperCase()}
        </Badge>
      </div>
    </div>
  );
};
