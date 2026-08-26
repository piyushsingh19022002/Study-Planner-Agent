import React from 'react';
import { Link } from 'react-router-dom';
import { Bot, User, Activity, AlertCircle, RefreshCw } from 'lucide-react';
import type { ChatMessage } from '../../types';
import { MarkdownContent } from './MarkdownContent';
import { ApprovalCard } from './ApprovalCard';
import { Button } from '../common/Button';

interface ChatMessageItemProps {
  message: ChatMessage;
  onApprove: (approvalId: string) => Promise<void>;
  onReject: (approvalId: string) => Promise<void>;
  onRetry?: () => void;
}

export const ChatMessageItem: React.FC<ChatMessageItemProps> = ({
  message,
  onApprove,
  onReject,
  onRetry,
}) => {
  const isUser = message.role === 'user';

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: isUser ? 'row-reverse' : 'row',
        alignItems: 'flex-start',
        gap: '0.75rem',
        margin: '0.75rem 0',
        animation: 'fadeIn var(--transition-fast) forwards',
      }}
    >
      {/* Avatar */}
      <div
        style={{
          width: '36px',
          height: '36px',
          borderRadius: 'var(--radius-md)',
          background: isUser
            ? 'var(--color-primary-600)'
            : 'linear-gradient(135deg, var(--color-primary-600), var(--color-purple))',
          color: '#ffffff',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexShrink: 0,
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        {isUser ? <User size={18} /> : <Bot size={20} />}
      </div>

      {/* Message Bubble Container */}
      <div
        style={{
          maxWidth: '75%',
          display: 'flex',
          flexDirection: 'column',
          alignItems: isUser ? 'flex-end' : 'flex-start',
        }}
      >
        {/* Header Name & Timestamp */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            marginBottom: '0.25rem',
            padding: '0 0.25rem',
          }}
        >
          <span style={{ fontSize: '0.775rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
            {isUser ? 'You' : 'Study Planner Agent'}
          </span>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
            {message.timestamp}
          </span>
        </div>

        {/* Bubble */}
        <div
          style={{
            padding: 'var(--space-4) var(--space-5)',
            borderRadius: 'var(--radius-lg)',
            backgroundColor: isUser ? 'var(--color-primary-600)' : 'var(--bg-card)',
            color: isUser ? '#ffffff' : 'var(--text-primary)',
            border: isUser ? 'none' : '1px solid var(--border-color)',
            boxShadow: 'var(--shadow-sm)',
            fontSize: '0.925rem',
            lineHeight: 1.55,
            wordBreak: 'break-word',
            borderTopRightRadius: isUser ? 'var(--radius-sm)' : 'var(--radius-lg)',
            borderTopLeftRadius: isUser ? 'var(--radius-lg)' : 'var(--radius-sm)',
          }}
        >
          {isUser ? (
            <p style={{ margin: 0, whiteSpace: 'pre-wrap', color: '#ffffff' }}>{message.content}</p>
          ) : (
            <MarkdownContent content={message.content} />
          )}

          {/* Embedded Approval Proposal Card */}
          {message.pendingApproval && (
            <ApprovalCard
              approval={message.pendingApproval}
              onApprove={onApprove}
              onReject={onReject}
            />
          )}

          {/* Error Alert Box */}
          {message.isError && (
            <div
              style={{
                marginTop: '0.5rem',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '0.75rem',
                padding: '0.5rem 0.75rem',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-danger-bg)',
                border: '1px solid var(--color-danger-border)',
                color: 'var(--color-danger)',
                fontSize: '0.825rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <AlertCircle size={15} />
                <span>Request could not be completed</span>
              </div>
              {onRetry && (
                <Button
                  variant="ghost"
                  size="sm"
                  icon={<RefreshCw size={13} />}
                  onClick={onRetry}
                  style={{ color: 'var(--color-danger)', padding: '0.2rem 0.5rem' }}
                >
                  Retry
                </Button>
              )}
            </div>
          )}
        </div>

        {/* Execution Metadata / Clickable Trace Link */}
        {!isUser && message.traceId && (
          <Link
            to={`/traces/${message.traceId}`}
            title="Inspect execution trace for this reasoning turn"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              marginTop: '0.35rem',
              padding: '0.1rem 0.35rem',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.725rem',
              color: 'var(--color-primary-400)',
              fontFamily: 'var(--font-mono)',
              textDecoration: 'none',
              transition: 'all var(--transition-fast)',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.backgroundColor = 'var(--bg-card)';
              e.currentTarget.style.textDecoration = 'underline';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.backgroundColor = 'transparent';
              e.currentTarget.style.textDecoration = 'none';
            }}
          >
            <Activity size={12} />
            <span>Trace: {message.traceId.slice(0, 8)}... (inspect)</span>
          </Link>
        )}
      </div>
    </div>
  );
};

