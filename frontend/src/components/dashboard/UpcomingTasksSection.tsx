import React from 'react';
import { Link } from 'react-router-dom';
import { CheckSquare, ArrowRight } from 'lucide-react';
import type { TaskDetail } from '../../types';
import { Card } from '../common/Card';
import { Badge } from '../common/Badge';
import { EmptyState } from '../common/EmptyState';
import { Button } from '../common/Button';

interface UpcomingTasksSectionProps {
  tasks: TaskDetail[];
  isLoading?: boolean;
}

export const UpcomingTasksSection: React.FC<UpcomingTasksSectionProps> = ({
  tasks,
  isLoading = false,
}) => {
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
      if (diffDays === 0) return 'Due today';
      if (diffDays === 1) return 'Due tomorrow';
      if (diffDays < 0) return `Past due (${Math.abs(diffDays)}d ago)`;
      return `Due in ${diffDays} days (${dueStr})`;
    } catch {
      return dueStr;
    }
  };

  return (
    <Card
      title="Upcoming Tasks"
      subtitle="Tracked in planner memory for scheduling"
      action={
        <Link to="/tasks">
          <Button variant="ghost" size="sm" icon={<ArrowRight size={14} />}>
            View All ({tasks.length})
          </Button>
        </Link>
      }
    >
      {isLoading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', padding: '1rem 0' }}>
          {[1, 2].map((i) => (
            <div
              key={i}
              style={{
                height: '56px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--bg-surface)',
                opacity: 0.6,
              }}
            />
          ))}
        </div>
      ) : tasks.length === 0 ? (
        <EmptyState
          icon={CheckSquare}
          title="No study tasks found"
          description="Create study tasks with due dates and estimated hours to help the AI agent build your plan."
          actionText="Add Study Task"
          onAction={() => {
            window.location.href = '/tasks';
          }}
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', marginTop: 'var(--space-2)' }}>
          {tasks.slice(0, 4).map((task) => (
            <div
              key={task.id}
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0.75rem var(--space-4)',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-color)',
              }}
            >
              <div>
                <span style={{ fontWeight: 600, fontSize: '0.9rem', color: 'var(--text-primary)' }}>
                  {task.name}
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginTop: '0.2rem', fontSize: '0.775rem', color: 'var(--text-muted)' }}>
                  <span>{getDueLabel(task.due)}</span>
                  <span>•</span>
                  <span>{task.estimated_hours} hr(s)</span>
                </div>
              </div>

              <Badge variant={getPriorityVariant(task.priority)}>
                {task.priority.toUpperCase()}
              </Badge>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};
