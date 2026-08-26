import React from 'react';
import { Link } from 'react-router-dom';
import { Bot, Sparkles, MessageSquare, ArrowRight } from 'lucide-react';
import { Button } from '../common/Button';

export const MemoryPromptCta: React.FC = () => {
  const examplePrompts = [
    'Remember that I prefer studying in the evening after 6 PM',
    'My target exam is DBMS on Friday',
    'Set my daily study duration limit to 4 hours',
    'My preferred subject is DSA',
  ];

  return (
    <div
      style={{
        padding: 'var(--space-6)',
        borderRadius: 'var(--radius-lg)',
        background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.12) 0%, rgba(139, 92, 246, 0.06) 100%)',
        border: '1px solid rgba(99, 102, 241, 0.25)',
        boxShadow: 'var(--shadow-sm)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-4)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-3)' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.25rem' }}>
            <Sparkles size={16} style={{ color: 'var(--color-primary-400)' }} />
            <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--color-primary-400)' }}>
              TEACH YOUR AI AGENT
            </span>
          </div>
          <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            How to add or update your preferences
          </h3>
          <p style={{ margin: '0.2rem 0 0 0', fontSize: '0.875rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            You can instruct your AI Agent in natural language. The Agent will execute the <code>save_memory</code> tool and persist your preferences here.
          </p>
        </div>

        <Link to="/chat">
          <Button variant="primary" size="sm" icon={<Bot size={15} />}>
            Open AI Chat
          </Button>
        </Link>
      </div>

      {/* Actionable Prompt Chips Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
          gap: '0.6rem',
        }}
      >
        {examplePrompts.map((prompt, idx) => (
          <Link
            key={idx}
            to="/chat"
            style={{
              padding: '0.65rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'var(--bg-card)',
              border: '1px solid var(--border-color)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '0.5rem',
              textDecoration: 'none',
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
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', overflow: 'hidden' }}>
              <MessageSquare size={14} style={{ color: 'var(--color-primary-400)', flexShrink: 0 }} />
              <span style={{ fontSize: '0.8rem', color: 'var(--text-primary)', fontWeight: 500, whiteSpace: 'nowrap', textOverflow: 'ellipsis', overflow: 'hidden' }}>
                "{prompt}"
              </span>
            </div>
            <ArrowRight size={13} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
          </Link>
        ))}
      </div>
    </div>
  );
};
