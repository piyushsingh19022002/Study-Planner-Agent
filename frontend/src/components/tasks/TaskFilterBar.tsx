import React from 'react';
import { Search, Plus } from 'lucide-react';
import { Button } from '../common/Button';

export type TaskFilterType = 'all' | 'pending' | 'completed' | 'high';

interface TaskFilterBarProps {
  searchQuery: string;
  onSearchChange: (q: string) => void;
  currentFilter: TaskFilterType;
  onFilterChange: (f: TaskFilterType) => void;
  onAddTask: () => void;
  totalCount: number;
}

export const TaskFilterBar: React.FC<TaskFilterBarProps> = ({
  searchQuery,
  onSearchChange,
  currentFilter,
  onFilterChange,
  onAddTask,
}) => {
  const filters: { id: TaskFilterType; label: string }[] = [
    { id: 'all', label: 'All Tasks' },
    { id: 'pending', label: 'Pending' },
    { id: 'high', label: 'High Priority' },
    { id: 'completed', label: 'Completed' },
  ];

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 'var(--space-4)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flex: 1, minWidth: '280px', flexWrap: 'wrap' }}>
        {/* Search Input */}
        <div style={{ position: 'relative', width: '100%', maxWidth: '300px' }}>
          <Search
            size={16}
            style={{
              position: 'absolute',
              left: '0.75rem',
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--text-muted)',
              pointerEvents: 'none',
            }}
          />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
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
            }}
            onFocus={(e) => {
              e.currentTarget.style.borderColor = 'var(--color-primary-400)';
            }}
            onBlur={(e) => {
              e.currentTarget.style.borderColor = 'var(--border-color)';
            }}
          />
        </div>

        {/* Filter Buttons */}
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
                backgroundColor: currentFilter === f.id ? 'var(--color-primary-50)' : 'var(--bg-card)',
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

      {/* Add Task Action */}
      <Button
        variant="primary"
        icon={<Plus size={16} />}
        onClick={onAddTask}
      >
        Add Study Task
      </Button>
    </div>
  );
};
