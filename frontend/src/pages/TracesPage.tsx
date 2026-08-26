import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { AlertCircle, RefreshCw } from 'lucide-react';
import type { TraceResponse } from '../types';
import { traceService } from '../services';
import {
  TraceSearchBar,
  TraceSummaryCard,
  TraceTimeline,
  TraceEmptyState,
} from '../components/traces';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';

export const TracesPage: React.FC = () => {
  const { traceId: routeTraceId } = useParams<{ traceId?: string }>();
  const navigate = useNavigate();

  const [currentTraceId, setCurrentTraceId] = useState<string>(routeTraceId || '');
  const [traceData, setTraceData] = useState<TraceResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchTrace = useCallback(async (id: string) => {
    if (!id.trim()) {
      setTraceData(null);
      setError(null);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const res = await traceService.getTrace(id.trim());
      if (res && res.success) {
        setTraceData(res);
      } else {
        setError(`Execution trace '${id}' was not found or contains no events.`);
        setTraceData(null);
      }
    } catch (err: any) {
      console.error('Error loading execution trace:', err);
      const msg =
        err?.status === 404
          ? `Execution trace '${id}' was not found. Please verify the Trace ID.`
          : err?.message || `Failed to retrieve execution trace for ID '${id}'.`;
      setError(msg);
      setTraceData(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Sync with URL route parameter
  useEffect(() => {
    if (routeTraceId && routeTraceId !== currentTraceId) {
      setCurrentTraceId(routeTraceId);
      fetchTrace(routeTraceId);
    } else if (routeTraceId) {
      fetchTrace(routeTraceId);
    }
  }, [routeTraceId, fetchTrace]);

  const handleSearch = (newId: string) => {
    const trimmed = newId.trim();
    if (!trimmed) return;
    setCurrentTraceId(trimmed);
    navigate(`/traces/${trimmed}`);
  };

  const handleRetry = () => {
    if (currentTraceId) {
      fetchTrace(currentTraceId);
    }
  };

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
      {/* 1. Header Card with Trace Search & Badges */}
      <Card>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 'var(--space-4)',
          }}
        >
          <div style={{ flex: 1, minWidth: '280px' }}>
            <TraceSearchBar
              initialValue={currentTraceId}
              onSearch={handleSearch}
              isLoading={isLoading}
            />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Badge variant="primary" dot>
              Structured Audit
            </Badge>
            <Badge variant="neutral">
              Safe & Redacted
            </Badge>
          </div>
        </div>
      </Card>

      {/* 2. Loading Skeleton View */}
      {isLoading && (
        <Card>
          <div
            style={{
              padding: 'var(--space-8) var(--space-4)',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '1rem',
              color: 'var(--text-secondary)',
            }}
          >
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '50%',
                border: '3px solid var(--border-color)',
                borderTopColor: 'var(--color-primary-500)',
                animation: 'spin 0.8s linear infinite',
              }}
            />
            <span style={{ fontSize: '0.9rem', fontWeight: 500 }}>
              Retrieving execution trace from backend...
            </span>
          </div>
        </Card>
      )}

      {/* 3. Error Alert View */}
      {error && !isLoading && (
        <Card>
          <div
            style={{
              padding: 'var(--space-4)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '1rem',
              backgroundColor: 'var(--color-danger-bg)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--color-danger-border)',
              color: 'var(--color-danger)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
              <AlertCircle size={20} style={{ flexShrink: 0 }} />
              <span style={{ fontSize: '0.9rem', fontWeight: 500 }}>{error}</span>
            </div>
            <Button
              variant="ghost"
              size="sm"
              icon={<RefreshCw size={14} />}
              onClick={handleRetry}
              style={{ color: 'var(--color-danger)' }}
            >
              Retry
            </Button>
          </div>
        </Card>
      )}

      {/* 4. Loaded Trace Details */}
      {traceData && !isLoading && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
          {/* Summary Overview */}
          <TraceSummaryCard trace={traceData} />

          {/* Timeline of Steps */}
          <TraceTimeline events={traceData.events || []} />
        </div>
      )}

      {/* 5. Empty State when no Trace ID is entered */}
      {!traceData && !isLoading && !error && (
        <TraceEmptyState />
      )}

      <style>{`
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};
