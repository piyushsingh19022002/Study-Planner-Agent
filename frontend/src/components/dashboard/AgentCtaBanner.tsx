import React from 'react';
import { Link } from 'react-router-dom';
import { Bot, Sparkles } from 'lucide-react';
import { Button } from '../common/Button';

export const AgentCtaBanner: React.FC = () => {
  return (
    <div
      style={{
        borderRadius: 'var(--radius-lg)',
        background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.16) 0%, rgba(139, 92, 246, 0.08) 100%)',
        border: '1px solid rgba(99, 102, 241, 0.3)',
        padding: 'var(--space-6)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 'var(--space-4)',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      <div style={{ maxWidth: '640px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.35rem' }}>
          <Sparkles size={16} style={{ color: 'var(--color-primary-400)' }} />
          <span style={{ fontSize: '0.825rem', fontWeight: 700, color: 'var(--color-primary-400)' }}>
            AUTONOMOUS STUDY ASSISTANT
          </span>
        </div>
        <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: '0 0 0.35rem 0' }}>
          Need help optimizing your study plan?
        </h2>
        <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', margin: 0, lineHeight: 1.5 }}>
          Ask the AI Agent to build a balanced study schedule, adapt around bottlenecks, and remember your constraints.
        </p>
      </div>

      <Link to="/chat">
        <Button variant="primary" icon={<Bot size={16} />}>
          Open AI Chat
        </Button>
      </Link>
    </div>
  );
};
