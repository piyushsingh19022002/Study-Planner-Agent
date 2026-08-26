import React, { useState } from 'react';
import { Search, ArrowRight, X } from 'lucide-react';
import { Button } from '../common/Button';

interface TraceSearchBarProps {
  initialValue?: string;
  onSearch: (traceId: string) => void;
  isLoading?: boolean;
}

export const TraceSearchBar: React.FC<TraceSearchBarProps> = ({
  initialValue = '',
  onSearch,
  isLoading = false,
}) => {
  const [value, setValue] = useState(initialValue);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = value.trim();
    if (trimmed) {
      onSearch(trimmed);
    }
  };

  const handleClear = () => {
    setValue('');
  };

  return (
    <form
      onSubmit={handleSubmit}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: '0.75rem',
        width: '100%',
        maxWidth: '560px',
      }}
    >
      <div
        style={{
          position: 'relative',
          flex: 1,
          display: 'flex',
          alignItems: 'center',
        }}
      >
        <Search
          size={16}
          style={{
            position: 'absolute',
            left: '0.85rem',
            color: 'var(--text-muted)',
            pointerEvents: 'none',
          }}
        />
        <input
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Enter Trace ID (e.g. 9a38f72c-80a1...)"
          disabled={isLoading}
          style={{
            width: '100%',
            padding: '0.6rem 2.25rem 0.6rem 2.4rem',
            backgroundColor: 'var(--bg-card)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            color: 'var(--text-primary)',
            fontSize: '0.875rem',
            fontFamily: 'var(--font-mono)',
            outline: 'none',
            transition: 'border-color var(--transition-fast)',
          }}
          onFocus={(e) => {
            e.currentTarget.style.borderColor = 'var(--color-primary-400)';
          }}
          onBlur={(e) => {
            e.currentTarget.style.borderColor = 'var(--border-color)';
          }}
        />
        {value && !isLoading && (
          <button
            type="button"
            onClick={handleClear}
            style={{
              position: 'absolute',
              right: '0.75rem',
              background: 'none',
              border: 'none',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              padding: '2px',
            }}
          >
            <X size={14} />
          </button>
        )}
      </div>

      <Button
        type="submit"
        variant="primary"
        size="sm"
        disabled={!value.trim() || isLoading}
        loading={isLoading}
        icon={<ArrowRight size={14} />}
      >
        Inspect
      </Button>
    </form>
  );
};
