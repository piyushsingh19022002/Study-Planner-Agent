import React, { useState, useRef, useEffect } from 'react';
import { Send } from 'lucide-react';
import { Button } from '../common/Button';

interface ChatComposerProps {
  onSendMessage: (message: string) => void;
  isLoading: boolean;
  placeholder?: string;
}

export const ChatComposer: React.FC<ChatComposerProps> = ({
  onSendMessage,
  isLoading,
  placeholder = 'Ask anything about your study schedule... (e.g. "Schedule DSA tomorrow for 2 hours")',
}) => {
  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea height
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 140)}px`;
    }
  }, [text]);

  const handleSend = () => {
    const trimmed = text.trim();
    if (!trimmed || isLoading) return;
    onSendMessage(trimmed);
    setText('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div
      style={{
        padding: 'var(--space-3) var(--space-4)',
        backgroundColor: 'var(--bg-card)',
        borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--border-color)',
        boxShadow: 'var(--shadow-md)',
        display: 'flex',
        flexDirection: 'column',
        gap: '0.5rem',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: '0.75rem' }}>
        <textarea
          ref={textareaRef}
          value={text}
          disabled={isLoading}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          rows={1}
          style={{
            flex: 1,
            padding: '0.5rem 0.25rem',
            backgroundColor: 'transparent',
            color: 'var(--text-primary)',
            border: 'none',
            outline: 'none',
            resize: 'none',
            fontSize: '0.925rem',
            lineHeight: 1.45,
            fontFamily: 'var(--font-sans)',
            maxHeight: '140px',
          }}
          aria-label="Message Study Planner Agent"
        />

        <Button
          variant="primary"
          onClick={handleSend}
          disabled={!text.trim() || isLoading}
          loading={isLoading}
          icon={<Send size={16} />}
          style={{ height: '38px', padding: '0 1rem', flexShrink: 0 }}
          aria-label="Send message"
        >
          Send
        </Button>
      </div>

      {/* Helper text on desktop */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 0.25rem',
          fontSize: '0.725rem',
          color: 'var(--text-muted)',
        }}
      >
        <span>Press <kbd style={{ fontFamily: 'var(--font-mono)', padding: '0.1rem 0.3rem', borderRadius: '4px', backgroundColor: 'var(--bg-surface)' }}>Enter</kbd> to send, <kbd style={{ fontFamily: 'var(--font-mono)', padding: '0.1rem 0.3rem', borderRadius: '4px', backgroundColor: 'var(--bg-surface)' }}>Shift + Enter</kbd> for new line</span>
        <span>{text.length} chars</span>
      </div>
    </div>
  );
};
