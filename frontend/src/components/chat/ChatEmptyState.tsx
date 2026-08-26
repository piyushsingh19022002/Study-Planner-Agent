import React from 'react';
import { Sparkles, Calendar, BookOpen, Clock, ShieldCheck } from 'lucide-react';

interface ChatEmptyStateProps {
  onSelectSuggestion: (prompt: string) => void;
  disabled?: boolean;
}

export const ChatEmptyState: React.FC<ChatEmptyStateProps> = ({
  onSelectSuggestion,
  disabled = false,
}) => {
  const suggestions = [
    {
      title: 'Create My Study Plan',
      prompt: 'Schedule DSA tomorrow for 2 hours and DBMS for 1 hour',
      icon: <Calendar size={18} />,
    },
    {
      title: 'Prepare For Exam',
      prompt: 'I have DBMS exam on Friday, plan my revision schedule',
      icon: <BookOpen size={18} />,
    },
    {
      title: 'Set Study Preferences',
      prompt: 'I prefer studying in the evening after 6 PM, limit daily hours to 4',
      icon: <Clock size={18} />,
    },
    {
      title: 'Modify Existing Schedule',
      prompt: 'Move my 6:00 PM DSA study session to 8:00 PM',
      icon: <ShieldCheck size={18} />,
    },
  ];

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 'var(--space-8) var(--space-4)',
        textAlign: 'center',
        gap: 'var(--space-6)',
        animation: 'fadeIn var(--transition-normal) forwards',
      }}
    >
      <div style={{ maxWidth: '520px' }}>
        <div
          style={{
            width: '56px',
            height: '56px',
            borderRadius: 'var(--radius-full)',
            backgroundColor: 'var(--color-primary-50)',
            color: 'var(--color-primary-600)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto var(--space-4) auto',
            boxShadow: 'var(--shadow-glow)',
          }}
        >
          <Sparkles size={28} />
        </div>

        <h2 style={{ fontSize: '1.4rem', fontWeight: 700, margin: '0 0 0.5rem 0' }}>
          How can I help you study today?
        </h2>

        <p style={{ fontSize: '0.925rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
          I am your autonomous study assistant. I can schedule your tasks, resolve bottlenecks, and manage your study preferences.
        </p>
      </div>

      {/* Actionable Suggestion Cards Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
          gap: 'var(--space-3)',
          width: '100%',
          maxWidth: '720px',
        }}
      >
        {suggestions.map((item, index) => (
          <button
            key={index}
            disabled={disabled}
            onClick={() => onSelectSuggestion(item.prompt)}
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-lg)',
              backgroundColor: 'var(--bg-card)',
              border: '1px solid var(--border-color)',
              boxShadow: 'var(--shadow-sm)',
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.75rem',
              textAlign: 'left',
              cursor: disabled ? 'not-allowed' : 'pointer',
              transition: 'all var(--transition-fast)',
              opacity: disabled ? 0.6 : 1,
            }}
            onMouseEnter={(e) => {
              if (!disabled) {
                e.currentTarget.style.borderColor = 'var(--color-primary-400)';
                e.currentTarget.style.transform = 'translateY(-2px)';
              }
            }}
            onMouseLeave={(e) => {
              if (!disabled) {
                e.currentTarget.style.borderColor = 'var(--border-color)';
                e.currentTarget.style.transform = 'translateY(0)';
              }
            }}
          >
            <div
              style={{
                width: '32px',
                height: '32px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--bg-surface)',
                color: 'var(--color-primary-400)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              {item.icon}
            </div>
            <div>
              <span style={{ fontWeight: 600, fontSize: '0.875rem', color: 'var(--text-primary)' }}>
                {item.title}
              </span>
              <p style={{ margin: '0.2rem 0 0 0', fontSize: '0.775rem', color: 'var(--text-muted)', lineHeight: 1.4 }}>
                "{item.prompt}"
              </p>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
};
