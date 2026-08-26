import React, { useState, useEffect, useCallback } from 'react';
import type { SessionDetail } from '../types';
import { scheduleService } from '../services';
import {
  ScheduleDateNav,
  ScheduleTimelineView,
} from '../components/schedule';
import { Card } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { AlertCircle, RefreshCw } from 'lucide-react';

export const SchedulePage: React.FC = () => {
  const getTodayIso = () => {
    const today = new Date();
    const y = today.getFullYear();
    const m = String(today.getMonth() + 1).padStart(2, '0');
    const d = String(today.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  };

  const [selectedDate, setSelectedDate] = useState<string>(getTodayIso());
  const [sessions, setSessions] = useState<SessionDetail[]>([]);
  const [isFeasible, setIsFeasible] = useState<boolean>(true);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadSchedule = useCallback(async (dateStr: string) => {
    setIsLoading(true);
    setError(null);

    try {
      const res = await scheduleService.getSchedule(dateStr);
      if (res && res.success) {
        setSessions(res.sessions || []);
        setIsFeasible(res.feasible ?? true);
        setWarnings(res.warnings || []);
      } else {
        setError('Unable to load schedule from backend.');
      }
    } catch (err: any) {
      console.error('Error loading schedule:', err);
      setError(err?.message || 'Failed to fetch schedule from backend.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSchedule(selectedDate);
  }, [selectedDate, loadSchedule]);

  const handleDateChange = (newDateStr: string) => {
    setSelectedDate(newDateStr);
  };

  const totalHours = sessions.reduce((sum, s) => sum + (s.hours || 0), 0);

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
      {/* 1. Date Navigation & Feasibility Header */}
      <Card>
        <ScheduleDateNav
          currentDateStr={selectedDate}
          onDateChange={handleDateChange}
          isFeasible={isFeasible}
          totalHours={totalHours}
          isLoading={isLoading}
        />
      </Card>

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
            onClick={() => loadSchedule(selectedDate)}
            style={{ color: 'var(--color-danger)' }}
          >
            Retry
          </Button>
        </div>
      )}

      {/* 3. Schedule Timeline & Warnings */}
      <ScheduleTimelineView
        sessions={sessions}
        warnings={warnings}
        isLoading={isLoading}
      />
    </div>
  );
};
