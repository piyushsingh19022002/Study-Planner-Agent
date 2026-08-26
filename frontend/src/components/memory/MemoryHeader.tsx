import React from 'react';
import { Brain, Search, RefreshCw, Sparkles } from 'lucide-react';
import { Button } from '../common/Button';

export type MemoryFilterType = 'all' | 'preferences' | 'goals';

interface MemoryHeaderProps {
  searchQuery: string;
  onSearchChange: (q: string) => void;
  currentFilter: MemoryFilterType;
  onFilterChange: (f: MemoryFilterType) => void;
  onRefresh: () => void;
  isLoading?: boolean;
}

export const MemoryHeader: React.FC<MemoryHeaderProps> = ({
  searchQuery,
  onSearchChange,
  currentFilter,
  onFilterChange,
  onRefresh,
  isLoading = false,
}) => {
  const filters: { id: MemoryFilterType; label: string }[] = [
    { id: 'all', label: 'All Memories' },
    { id: 'preferences', label: 'Study Preferences' },
    { id: 'goals', label: 'Exam Goals' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
      {/* Top Banner Card */}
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
              background: 'linear-gradient(135deg, var(--color-primary-600), var(--color-purple))',
              color: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <Brain size={22} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.2rem' }}>
              <Sparkles size={15} style={{ color: 'var(--color-primary-400)' }} />
              <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--color-primary-400)' }}>
                PERSISTENT KNOWLEDGE STORE
              </span>
            </div>
            <h1 style={{ margin: 0, fontSize: '1.4rem', fontWeight: 800 }}>
              Memory & Preferences
            </h1>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: '0.25rem 0 0 0' }}>
              The Study Planner Agent remembers your study habits, daily capacity limits, and exam targets across sessions to personalize your timetable.
            </p>
          </div>
        </div>

        <Button
          variant="secondary"
          size="sm"
          icon={<RefreshCw size={14} style={{ animation: isLoading ? 'spin 1s linear infinite' : undefined }} />}
          onClick={onRefresh}
          disabled={isLoading}
          title="Refresh memories"
        >
          {isLoading ? 'Updating...' : 'Refresh'}
        </Button>
      </div>

      {/* Search & Filter Bar */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 'var(--space-4)',
          padding: 'var(--space-4) var(--space-6)',
          backgroundColor: 'var(--bg-card)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border-color)',
        }}
      >
        <div style={{ position: 'relative', width: '100%', maxWidth: '320px' }}>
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
            placeholder="Search by key or value (e.g. evening, DSA)..."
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
