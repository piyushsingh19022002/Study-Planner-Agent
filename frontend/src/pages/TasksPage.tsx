import React, { useState, useEffect, useCallback } from 'react';
import type { TaskDetail, TaskCreateRequest } from '../types';
import { taskService } from '../services';
import {
  TaskModal,
  TaskItemCard,
  TaskFilterBar,
  type TaskFilterType,
} from '../components/tasks';
import { Card } from '../components/common/Card';
import { EmptyState } from '../components/common/EmptyState';
import { Button } from '../components/common/Button';
import { CheckSquare, AlertCircle, RefreshCw, CheckCircle2 } from 'lucide-react';

export const TasksPage: React.FC = () => {
  const [tasks, setTasks] = useState<TaskDetail[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [currentFilter, setCurrentFilter] = useState<TaskFilterType>('all');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successToast, setSuccessToast] = useState<string | null>(null);

  const loadTasks = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const res = await taskService.listTasks();
      if (res && res.success) {
        setTasks(res.tasks || []);
      } else {
        setError('Unable to load tasks from TaskMemory.');
      }
    } catch (err: any) {
      console.error('Error loading tasks:', err);
      setError(err?.message || 'Failed to fetch tasks from backend.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  const handleCreateTask = async (data: TaskCreateRequest) => {
    setIsCreating(true);
    try {
      const created = await taskService.createTask(data);
      setSuccessToast(`Task "${created.name}" added to planner memory.`);
      setTimeout(() => setSuccessToast(null), 4000);
      await loadTasks();
    } finally {
      setIsCreating(false);
    }
  };

  // Client-side filtering & search
  const filteredTasks = tasks.filter((t) => {
    // 1. Search Query
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      if (!t.name.toLowerCase().includes(q)) return false;
    }

    // 2. Filter Category
    if (currentFilter === 'pending') return t.status === 'pending';
    if (currentFilter === 'completed') return t.status === 'completed';
    if (currentFilter === 'high') return t.priority.toLowerCase() === 'high';

    return true;
  });

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-6)',
        maxWidth: '1000px',
        margin: '0 auto',
        width: '100%',
        animation: 'fadeIn var(--transition-normal) forwards',
      }}
    >
      {/* 1. Header with Search, Filter Tabs & Add Button */}
      <Card>
        <TaskFilterBar
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          currentFilter={currentFilter}
          onFilterChange={setCurrentFilter}
          onAddTask={() => setIsModalOpen(true)}
          totalCount={tasks.length}
        />
      </Card>

      {/* 2. Success Toast Notification */}
      {successToast && (
        <div
          style={{
            padding: 'var(--space-3) var(--space-5)',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--color-success-bg)',
            border: '1px solid var(--color-success-border)',
            color: 'var(--color-success)',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            animation: 'fadeIn var(--transition-fast) forwards',
          }}
        >
          <CheckCircle2 size={18} />
          <span>{successToast}</span>
        </div>
      )}

      {/* 3. Error Alert View */}
      {error && !isLoading && (
        <div
          style={{
            padding: 'var(--space-4) var(--space-5)',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--color-danger-bg)',
            border: '1px solid var(--color-danger-border)',
            color: 'var(--color-danger)',
            fontSize: '0.9rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            icon={<RefreshCw size={14} />}
            onClick={loadTasks}
            style={{ color: 'var(--color-danger)' }}
          >
            Retry
          </Button>
        </div>
      )}

      {/* 4. Tasks List Container */}
      <Card
        title="Planner Tasks Memory"
        subtitle={`Displaying ${filteredTasks.length} of ${tasks.length} academic deadlines & study items`}
        icon={<CheckSquare size={18} />}
      >
        {isLoading ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', padding: '1rem 0' }}>
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                style={{
                  height: '64px',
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
            description="TaskMemory stores the academic deadlines that the deterministic scheduler allocates. Add your first task to get started."
            actionText="Add Study Task"
            onAction={() => setIsModalOpen(true)}
          />
        ) : filteredTasks.length === 0 ? (
          <div style={{ padding: '2.5rem 1rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            <p style={{ margin: 0, fontSize: '0.925rem' }}>
              No tasks match your search query <strong>"{searchQuery}"</strong> or selected filter.
            </p>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearchQuery('');
                setCurrentFilter('all');
              }}
              style={{ marginTop: '0.75rem' }}
            >
              Clear Filters
            </Button>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', marginTop: 'var(--space-2)' }}>
            {filteredTasks.map((t) => (
              <TaskItemCard key={t.id} task={t} />
            ))}
          </div>
        )}
      </Card>

      {/* 5. Add Task Modal */}
      <TaskModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSubmit={handleCreateTask}
        isLoading={isCreating}
      />
    </div>
  );
};
