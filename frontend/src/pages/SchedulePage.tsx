import React from 'react';
import { Calendar as CalendarIcon, Clock, ChevronLeft, ChevronRight } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { EmptyState } from '../components/common/EmptyState';

export const SchedulePage: React.FC = () => {
  const today = new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Date Navigation & Controls Header */}
      <Card>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div
              style={{
                width: '38px',
                height: '38px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-primary-50)',
                color: 'var(--color-primary-600)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <CalendarIcon size={20} />
            </div>
            <div>
              <h3 style={{ margin: 0 }}>{today}</h3>
              <p style={{ margin: 0, fontSize: '0.825rem', color: 'var(--text-muted)' }}>
                Target: 6.0 study hours capacity
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Button variant="secondary" size="sm" icon={<ChevronLeft size={16} />} disabled>
              Previous Day
            </Button>
            <Button variant="secondary" size="sm" disabled>
              Today
            </Button>
            <Button variant="secondary" size="sm" icon={<ChevronRight size={16} />} disabled>
              Next Day
            </Button>
          </div>
        </div>
      </Card>

      {/* Schedule Content Area */}
      <Card title="Deterministic Study Sessions" subtitle="Allocated study blocks matching strict capacity and priority rules">
        <EmptyState
          icon={Clock}
          title="No study sessions scheduled for this date"
          description="The deterministic scheduler computes study blocks based on active tasks in memory. Ask the AI agent in Chat to generate your timetable."
          actionText="Open AI Chat"
          actionDisabled
        />
      </Card>
    </div>
  );
};
