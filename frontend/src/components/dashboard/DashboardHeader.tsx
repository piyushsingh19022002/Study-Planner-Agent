import React from 'react';
import { RefreshCw, Calendar as CalendarIcon, Sparkles } from 'lucide-react';
import { Button } from '../common/Button';

interface DashboardHeaderProps {
  onRefresh: () => void;
  isLoading: boolean;
}

export const DashboardHeader: React.FC<DashboardHeaderProps> = ({
  onRefresh,
  isLoading,
}) => {
  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  };

  const formattedDate = new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  });

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 'var(--space-4)',
        paddingBottom: 'var(--space-2)',
      }}
    >
      <div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.2rem' }}>
          <Sparkles size={16} style={{ color: 'var(--color-primary-400)' }} />
          <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-primary-400)' }}>
            Study Overview
          </span>
        </div>
        <h1 style={{ fontSize: '1.65rem', fontWeight: 800, margin: 0 }}>
          {getGreeting()}, Student
        </h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.25rem', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
          <CalendarIcon size={14} />
          <span>{formattedDate}</span>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
        <Button
          variant="secondary"
          size="sm"
          icon={<RefreshCw size={14} style={{ animation: isLoading ? 'spin 1s linear infinite' : undefined }} />}
          onClick={onRefresh}
          disabled={isLoading}
          title="Refresh dashboard data"
        >
          {isLoading ? 'Updating...' : 'Refresh'}
        </Button>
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
