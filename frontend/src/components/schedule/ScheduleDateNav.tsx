import React from 'react';
import { Calendar as CalendarIcon, ChevronLeft, ChevronRight, Clock } from 'lucide-react';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';

interface ScheduleDateNavProps {
  currentDateStr: string; // YYYY-MM-DD
  onDateChange: (dateStr: string) => void;
  isFeasible: boolean;
  totalHours: number;
  isLoading?: boolean;
}

export const ScheduleDateNav: React.FC<ScheduleDateNavProps> = ({
  currentDateStr,
  onDateChange,
  isFeasible,
  totalHours,
  isLoading = false,
}) => {
  const getDisplayDate = (dStr: string) => {
    try {
      const parts = dStr.split('-').map(Number);
      const d = new Date(parts[0], parts[1] - 1, parts[2]);
      return d.toLocaleDateString('en-US', {
        weekday: 'long',
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      });
    } catch {
      return dStr;
    }
  };

  const handlePrevDay = () => {
    const parts = currentDateStr.split('-').map(Number);
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    d.setDate(d.getDate() - 1);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    onDateChange(`${y}-${m}-${day}`);
  };

  const handleNextDay = () => {
    const parts = currentDateStr.split('-').map(Number);
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    d.setDate(d.getDate() + 1);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    onDateChange(`${y}-${m}-${day}`);
  };

  const handleToday = () => {
    const today = new Date();
    const y = today.getFullYear();
    const m = String(today.getMonth() + 1).padStart(2, '0');
    const d = String(today.getDate()).padStart(2, '0');
    onDateChange(`${y}-${m}-${d}`);
  };

  const todayIso = (() => {
    const t = new Date();
    const y = t.getFullYear();
    const m = String(t.getMonth() + 1).padStart(2, '0');
    const d = String(t.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  })();

  const isToday = currentDateStr === todayIso;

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
      {/* Left Date Info */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
        <div
          style={{
            width: '42px',
            height: '42px',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--color-primary-50)',
            color: 'var(--color-primary-600)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <CalendarIcon size={22} />
        </div>

        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 800 }}>
              {getDisplayDate(currentDateStr)}
            </h3>
            {isToday && <Badge variant="primary">TODAY</Badge>}
            <Badge variant={isFeasible ? 'success' : 'danger'}>
              {isFeasible ? 'FEASIBLE' : 'INFEASIBLE'}
            </Badge>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.2rem', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            <Clock size={13} />
            <span>Allocated: {totalHours.toFixed(1)} hrs</span>
            <span>•</span>
            <span>Max limit: 6.0 hrs/day</span>
          </div>
        </div>
      </div>

      {/* Right Navigation Buttons */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
        <Button
          variant="secondary"
          size="sm"
          icon={<ChevronLeft size={16} />}
          onClick={handlePrevDay}
          disabled={isLoading}
          title="Previous day"
        >
          Prev Day
        </Button>

        <Button
          variant={isToday ? 'primary' : 'secondary'}
          size="sm"
          onClick={handleToday}
          disabled={isLoading || isToday}
        >
          Today
        </Button>

        <Button
          variant="secondary"
          size="sm"
          icon={<ChevronRight size={16} />}
          onClick={handleNextDay}
          disabled={isLoading}
          title="Next day"
        >
          Next Day
        </Button>
      </div>
    </div>
  );
};
