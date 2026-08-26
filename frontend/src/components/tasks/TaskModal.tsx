import React, { useState } from 'react';
import { X, CheckSquare, AlertCircle } from 'lucide-react';
import type { TaskCreateRequest, TaskPriority } from '../../types';
import { Button } from '../common/Button';
import { Input } from '../common/Input';

interface TaskModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: TaskCreateRequest) => Promise<void>;
  isLoading?: boolean;
}

export const TaskModal: React.FC<TaskModalProps> = ({
  isOpen,
  onClose,
  onSubmit,
  isLoading = false,
}) => {
  // Default due date to tomorrow in YYYY-MM-DD
  const getDefaultDueDate = () => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const y = tomorrow.getFullYear();
    const m = String(tomorrow.getMonth() + 1).padStart(2, '0');
    const d = String(tomorrow.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  };

  const [name, setName] = useState('');
  const [due, setDue] = useState(getDefaultDueDate());
  const [estimatedHours, setEstimatedHours] = useState('2.0');
  const [priority, setPriority] = useState<TaskPriority>('medium');
  const [formError, setFormError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const trimmedName = name.trim();
    if (!trimmedName) {
      setFormError('Task name is required.');
      return;
    }

    if (!due || !/^\d{4}-\d{2}-\d{2}$/.test(due.trim())) {
      setFormError('Due date must be in YYYY-MM-DD format.');
      return;
    }

    const hoursNum = parseFloat(estimatedHours);
    if (isNaN(hoursNum) || hoursNum <= 0 || hoursNum > 100) {
      setFormError('Estimated hours must be a number between 0.1 and 100.');
      return;
    }

    try {
      await onSubmit({
        name: trimmedName,
        due: due.trim(),
        estimated_hours: hoursNum,
        priority,
      });

      // Reset and close
      setName('');
      setDue(getDefaultDueDate());
      setEstimatedHours('2.0');
      setPriority('medium');
      onClose();
    } catch (err: any) {
      setFormError(err?.message || 'Failed to create task. Please verify your inputs.');
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.65)',
        backdropFilter: 'blur(4px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 'var(--z-modal)',
        padding: 'var(--space-4)',
        animation: 'fadeIn var(--transition-fast) forwards',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget && !isLoading) onClose();
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '480px',
          backgroundColor: 'var(--bg-card)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border-color)',
          boxShadow: 'var(--shadow-xl)',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: 'var(--space-4) var(--space-6)',
            borderBottom: '1px solid var(--border-color)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            backgroundColor: 'var(--bg-surface)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <CheckSquare size={18} style={{ color: 'var(--color-primary-400)' }} />
            <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 700 }}>
              Add Study Task
            </h3>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={isLoading}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--text-muted)',
              cursor: isLoading ? 'not-allowed' : 'pointer',
              padding: '4px',
            }}
          >
            <X size={18} />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} style={{ padding: 'var(--space-6)', display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          {formError && (
            <div
              style={{
                padding: 'var(--space-3) var(--space-4)',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-danger-bg)',
                border: '1px solid var(--color-danger-border)',
                color: 'var(--color-danger)',
                fontSize: '0.85rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
              }}
            >
              <AlertCircle size={16} style={{ flexShrink: 0 }} />
              <span>{formError}</span>
            </div>
          )}

          {/* Task Name */}
          <Input
            label="Task / Subject Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. DBMS Exam Revision, DSA Practice"
            disabled={isLoading}
            required
            autoFocus
          />

          {/* Due Date & Estimated Hours */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'var(--space-4)' }}>
            <Input
              label="Due Date"
              type="date"
              value={due}
              onChange={(e) => setDue(e.target.value)}
              disabled={isLoading}
              required
            />

            <Input
              label="Est. Hours"
              type="number"
              step="0.5"
              min="0.5"
              max="100"
              value={estimatedHours}
              onChange={(e) => setEstimatedHours(e.target.value)}
              placeholder="e.g. 2.0"
              disabled={isLoading}
              required
            />
          </div>

          {/* Priority Selection */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label style={{ fontSize: '0.825rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
              Priority Level
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.5rem' }}>
              {(['low', 'medium', 'high'] as TaskPriority[]).map((p) => (
                <button
                  key={p}
                  type="button"
                  disabled={isLoading}
                  onClick={() => setPriority(p)}
                  style={{
                    padding: '0.5rem',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid',
                    borderColor: priority === p ? 'var(--color-primary-400)' : 'var(--border-color)',
                    backgroundColor: priority === p ? 'var(--color-primary-50)' : 'var(--bg-input)',
                    color: priority === p ? 'var(--color-primary-600)' : 'var(--text-secondary)',
                    fontWeight: priority === p ? 700 : 500,
                    fontSize: '0.825rem',
                    textTransform: 'uppercase',
                    cursor: 'pointer',
                    transition: 'all var(--transition-fast)',
                  }}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          {/* Footer Buttons */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'flex-end',
              gap: '0.75rem',
              marginTop: 'var(--space-2)',
              paddingTop: 'var(--space-4)',
              borderTop: '1px solid var(--border-color)',
            }}
          >
            <Button
              type="button"
              variant="secondary"
              onClick={onClose}
              disabled={isLoading}
            >
              Cancel
            </Button>

            <Button
              type="submit"
              variant="primary"
              loading={isLoading}
              disabled={isLoading}
            >
              Add Task
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
