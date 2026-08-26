import React, { useState, useEffect, useCallback } from 'react';
import type { MemoryItem } from '../types';
import { memoryService } from '../services';
import {
  MemoryHeader,
  MemoryItemCard,
  MemoryPromptCta,
  MemoryEmptyState,
  type MemoryFilterType,
} from '../components/memory';
import { Card } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { AlertCircle, RefreshCw, Bookmark } from 'lucide-react';

export const MemoryPage: React.FC = () => {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [currentFilter, setCurrentFilter] = useState<MemoryFilterType>('all');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMemories = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const res = await memoryService.listMemories();
      if (res && res.success) {
        setMemories(res.memories || []);
      } else {
        setError('Unable to load memories from backend.');
      }
    } catch (err: any) {
      console.error('Error loading memories:', err);
      setError(err?.message || 'Failed to fetch memory store from backend.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMemories();
  }, [loadMemories]);

  // Client-side filtering & search
  const filteredMemories = memories.filter((m) => {
    // 1. Search Query
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      const matchKey = m.key.toLowerCase().includes(q);
      const matchVal = m.value.toLowerCase().includes(q);
      if (!matchKey && !matchVal) return false;
    }

    // 2. Category Filter
    if (currentFilter === 'preferences') {
      const k = m.key.toLowerCase();
      return k.includes('prefer') || k.includes('study') || k.includes('hour') || k.includes('duration') || k.includes('time');
    }
    if (currentFilter === 'goals') {
      const k = m.key.toLowerCase();
      return k.includes('exam') || k.includes('goal') || k.includes('target');
    }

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
      {/* 1. Header Banner with Search & Filters */}
      <MemoryHeader
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        currentFilter={currentFilter}
        onFilterChange={setCurrentFilter}
        onRefresh={loadMemories}
        isLoading={isLoading}
      />

      {/* 2. Error Alert View */}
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
            onClick={loadMemories}
            style={{ color: 'var(--color-danger)' }}
          >
            Retry
          </Button>
        </div>
      )}

      {/* 3. Interactive Callout: How to Teach Preferences to AI */}
      <MemoryPromptCta />

      {/* 4. Memories Grid Container */}
      <Card
        title="Stored Agent Memories"
        subtitle={`Displaying ${filteredMemories.length} of ${memories.length} persistent user preferences`}
        icon={<Bookmark size={18} />}
      >
        {isLoading ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 'var(--space-4)', padding: '1rem 0' }}>
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                style={{
                  height: '140px',
                  borderRadius: 'var(--radius-lg)',
                  backgroundColor: 'var(--bg-surface)',
                  opacity: 0.6,
                }}
              />
            ))}
          </div>
        ) : memories.length === 0 ? (
          <MemoryEmptyState />
        ) : filteredMemories.length === 0 ? (
          <div style={{ padding: '2.5rem 1rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            <p style={{ margin: 0, fontSize: '0.925rem' }}>
              No memories match your search query <strong>"{searchQuery}"</strong> or selected filter.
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
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
              gap: 'var(--space-4)',
              marginTop: 'var(--space-2)',
            }}
          >
            {filteredMemories.map((m) => (
              <MemoryItemCard key={m.key} memory={m} />
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};
