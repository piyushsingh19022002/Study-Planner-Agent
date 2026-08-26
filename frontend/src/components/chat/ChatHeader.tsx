import React from 'react';
import { Bot, PlusCircle } from 'lucide-react';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';

interface ChatHeaderProps {
  onNewConversation: () => void;
  isReady?: boolean;
  hasMessages?: boolean;
}

export const ChatHeader: React.FC<ChatHeaderProps> = ({
  onNewConversation,
  isReady = true,
  hasMessages = false,
}) => {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 'var(--space-3)',
        padding: 'var(--space-4) var(--space-6)',
        backgroundColor: 'var(--bg-card)',
        borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--border-color)',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      {/* Left Agent Branding */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
        <div
          style={{
            width: '40px',
            height: '40px',
            borderRadius: 'var(--radius-md)',
            background: 'linear-gradient(135deg, var(--color-primary-600), var(--color-purple))',
            color: '#ffffff',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: 'var(--shadow-sm)',
          }}
        >
          <Bot size={22} />
        </div>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <h2 style={{ fontSize: '1.05rem', fontWeight: 700, margin: 0 }}>
              AI Study Assistant
            </h2>
            <Badge variant={isReady ? 'success' : 'warning'} dot>
              {isReady ? 'Ready' : 'Connecting'}
            </Badge>
          </div>
          <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            Deterministic Scheduler + Multi-Turn Memory + Human Safety
          </p>
        </div>
      </div>

      {/* Right: New Conversation Action */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <Button
          variant="secondary"
          size="sm"
          icon={<PlusCircle size={15} />}
          onClick={onNewConversation}
          disabled={!hasMessages}
          title="Start fresh conversation"
        >
          New Conversation
        </Button>
      </div>
    </div>
  );
};
