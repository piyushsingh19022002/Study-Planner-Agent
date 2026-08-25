import React from 'react';
import { CheckSquare, Plus, Search } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { Badge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';

export const TasksPage: React.FC = () => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Controls & Filter Bar */}
      <Card>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flex: 1, minWidth: '240px' }}>
            <div style={{ position: 'relative', width: '100%', maxWidth: '320px' }}>
              <Search
                size={16}
                style={{
                  position: 'absolute',
                  left: '0.75rem',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  color: 'var(--text-muted)',
                }}
              />
              <input
                type="text"
                disabled
                placeholder="Search tasks..."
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

            <div style={{ display: 'flex', gap: '0.35rem' }}>
              <Badge variant="primary">All</Badge>
              <Badge variant="neutral">High Priority</Badge>
              <Badge variant="neutral">Pending</Badge>
            </div>
          </div>

          <Button
            variant="primary"
            icon={<Plus size={16} />}
            disabled
            title="Task creation form (Commit 24)"
          >
            Add Study Task
          </Button>
        </div>
      </Card>

      {/* Task List Container */}
      <Card title="Planner Tasks Memory" subtitle="All academic deadlines, study items, and estimated hours stored in TaskMemory">
        <EmptyState
          icon={CheckSquare}
          title="No study tasks found"
          description="TaskMemory stores the tasks that the AI agent uses to build your schedule. You can create tasks manually or ask the agent in Chat."
          actionText="Create New Task"
          actionDisabled
        />
      </Card>
    </div>
  );
};
