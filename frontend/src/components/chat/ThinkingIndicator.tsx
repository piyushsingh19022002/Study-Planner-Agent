import React, { useState, useEffect } from 'react';
import { Bot, Sparkles } from 'lucide-react';

const thinkingPhases = [
  'Agent is analyzing study goals...',
  'Evaluating schedule constraints & preferences...',
  'Executing tools & computing optimal timetable...',
  'Synthesizing personalized study plan...',
];

export const ThinkingIndicator: React.FC = () => {
  const [phaseIndex, setPhaseIndex] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setPhaseIndex((prev) => (prev + 1) % thinkingPhases.length);
    }, 1800);
    return () => clearInterval(interval);
  }, []);

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'flex-start',
        gap: '0.75rem',
        margin: '0.75rem 0',
        animation: 'fadeIn var(--transition-fast) forwards',
      }}
    >
      <div
        style={{
          width: '36px',
          height: '36px',
          borderRadius: 'var(--radius-md)',
          background: 'linear-gradient(135deg, var(--color-primary-600), var(--color-purple))',
          color: '#ffffff',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexShrink: 0,
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <Bot size={20} />
      </div>

      <div
        style={{
          padding: '0.75rem 1.15rem',
          borderRadius: 'var(--radius-lg)',
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-color)',
          boxShadow: 'var(--shadow-sm)',
          display: 'flex',
          alignItems: 'center',
          gap: '0.65rem',
        }}
      >
        <Sparkles size={16} style={{ color: 'var(--color-primary-400)', animation: 'spin 4s linear infinite' }} />
        <span
          style={{
            fontSize: '0.875rem',
            color: 'var(--text-secondary)',
            fontWeight: 500,
            transition: 'opacity var(--transition-fast)',
          }}
        >
          {thinkingPhases[phaseIndex]}
        </span>
        <div style={{ display: 'flex', gap: '4px', alignItems: 'center', marginLeft: '0.25rem' }}>
          <span className="dot dot-1" />
          <span className="dot dot-2" />
          <span className="dot dot-3" />
        </div>
      </div>

      <style>{`
        .dot {
          width: 5px;
          height: 5px;
          border-radius: 50%;
          background-color: var(--color-primary-400);
          display: inline-block;
          animation: dotBounce 1.4s infinite ease-in-out both;
        }
        .dot-1 { animation-delay: -0.32s; }
        .dot-2 { animation-delay: -0.16s; }
        @keyframes dotBounce {
          0%, 80%, 100% { transform: scale(0.4); opacity: 0.4; }
          40% { transform: scale(1); opacity: 1; }
        }
      `}</style>
    </div>
  );
};
