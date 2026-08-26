import React from 'react';
import { Bookmark, Clock, Bot } from 'lucide-react';
import type { MemoryItem } from '../../types';
import { Badge } from '../common/Badge';

interface MemoryItemCardProps {
  memory: MemoryItem;
}

export const MemoryItemCard: React.FC<MemoryItemCardProps> = ({ memory }) => {
  // Convert snake_case key to Capitalized Words
  const humanizeKey = (rawKey: string): string => {
    return rawKey
      .replace(/_/g, ' ')
      .replace(/\b\w/g, (char) => char.toUpperCase());
  };

  // Try parsing JSON if value is structured
  let isJson = false;
  let formattedValue: string = memory.value;
  try {
    if (memory.value.startsWith('{') || memory.value.startsWith('[')) {
      const parsed = JSON.parse(memory.value);
      formattedValue = JSON.stringify(parsed, null, 2);
      isJson = true;
    }
  } catch {
    isJson = false;
  }

  const formattedDate = memory.created_at
    ? new Date(memory.created_at).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
    : null;

  return (
    <div
      style={{
        padding: 'var(--space-5)',
        borderRadius: 'var(--radius-lg)',
        backgroundColor: 'var(--bg-card)',
        border: '1px solid var(--border-color)',
        boxShadow: 'var(--shadow-sm)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-3)',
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
      {/* Header: Humanized Key + Badge */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Bookmark size={17} style={{ color: 'var(--color-primary-400)' }} />
          <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            {humanizeKey(memory.key)}
          </h3>
        </div>

        <Badge variant="primary" dot>
          ACTIVE MEMORY
        </Badge>
      </div>

      {/* Raw Key Identifier Pill */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
        <span style={{ fontSize: '0.725rem', color: 'var(--text-muted)' }}>Key:</span>
        <code
          style={{
            fontSize: '0.75rem',
            fontFamily: 'var(--font-mono)',
            padding: '0.1rem 0.4rem',
            borderRadius: '4px',
            backgroundColor: 'var(--bg-surface)',
            color: 'var(--text-secondary)',
          }}
        >
          {memory.key}
        </code>
      </div>

      {/* Stored Value Display */}
      <div
        style={{
          padding: 'var(--space-3) var(--space-4)',
          borderRadius: 'var(--radius-md)',
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border-color)',
        }}
      >
        {isJson ? (
          <pre
            style={{
              margin: 0,
              fontSize: '0.825rem',
              fontFamily: 'var(--font-mono)',
              color: 'var(--text-primary)',
              overflowX: 'auto',
              lineHeight: 1.45,
            }}
          >
            <code>{formattedValue}</code>
          </pre>
        ) : (
          <p
            style={{
              margin: 0,
              fontSize: '0.925rem',
              fontWeight: 600,
              color: 'var(--text-primary)',
              lineHeight: 1.4,
              wordBreak: 'break-word',
            }}
          >
            {memory.value}
          </p>
        )}
      </div>

      {/* Footer: Metadata & Safety Indicator */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '0.5rem',
          marginTop: '0.2rem',
          paddingTop: 'var(--space-2)',
          fontSize: '0.75rem',
          color: 'var(--text-muted)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
          <Bot size={13} style={{ color: 'var(--color-primary-400)' }} />
          <span>Used during agent planning</span>
        </div>

        {formattedDate && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            <Clock size={12} />
            <span>Saved {formattedDate}</span>
          </div>
        )}
      </div>
    </div>
  );
};
