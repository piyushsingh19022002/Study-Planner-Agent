import React, { useState, useEffect, useRef } from 'react';
import type { ChatMessage } from '../types';
import { agentService, approvalService } from '../services';
import {
  ChatHeader,
  ChatEmptyState,
  ChatMessageItem,
  ChatComposer,
  ThinkingIndicator,
} from '../components/chat';
import { Card } from '../components/common/Card';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { Button } from '../components/common/Button';

export const ChatPage: React.FC = () => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | undefined>(undefined);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);
  const [isReady, setIsReady] = useState(true);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Check API health on mount
  useEffect(() => {
    agentService
      .checkHealth()
      .then(() => setIsReady(true))
      .catch(() => setIsReady(false));
  }, []);

  // Auto-scroll to latest message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const handleSendMessage = async (text: string) => {
    if (!text.trim() || isLoading) return;

    const userTimestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const userMessage: ChatMessage = {
      id: `user-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      role: 'user',
      content: text.trim(),
      timestamp: userTimestamp,
    };

    setMessages((prev) => [...prev, userMessage]);
    setError(null);
    setLastFailedMessage(null);
    setIsLoading(true);

    try {
      const res = await agentService.chat({
        message: text.trim(),
        conversation_id: conversationId,
      });

      // Update multi-turn session id
      if (res.conversation_id) {
        setConversationId(res.conversation_id);
      }

      const agentTimestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      const assistantMessage: ChatMessage = {
        id: `agent-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        role: 'assistant',
        content: res.response,
        timestamp: agentTimestamp,
        status: res.status,
        traceId: res.trace_id,
        pendingApproval: res.pending_approval,
      };

      setMessages((prev) => [...prev, assistantMessage]);
      setIsReady(true);
    } catch (err: any) {
      console.error('Agent chat error:', err);
      const errorMsg =
        err?.message || 'Unable to reach the Study Planner Agent. Please ensure the backend is running.';
      setError(errorMsg);
      setLastFailedMessage(text.trim());

      // Add visual error message in chat stream
      const errorTimestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      const errorAssistantMessage: ChatMessage = {
        id: `error-${Date.now()}`,
        role: 'assistant',
        content: errorMsg,
        timestamp: errorTimestamp,
        status: 'error',
        isError: true,
      };

      setMessages((prev) => [...prev, errorAssistantMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewConversation = () => {
    setMessages([]);
    setConversationId(undefined);
    setError(null);
    setLastFailedMessage(null);
  };

  const handleApprove = async (approvalId: string) => {
    const res = await approvalService.approve(approvalId);

    // Update the pendingApproval status in existing message
    setMessages((prev) =>
      prev.map((msg) => {
        if (msg.pendingApproval?.approval_id === approvalId) {
          return {
            ...msg,
            pendingApproval: {
              ...msg.pendingApproval,
              status: 'executed',
            },
          };
        }
        return msg;
      })
    );

    // Append confirmation in chat
    const confirmTimestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const confirmMessage: ChatMessage = {
      id: `system-${Date.now()}`,
      role: 'assistant',
      content: `**Action Confirmed:** ${res.message || 'Schedule modification has been approved and applied.'}`,
      timestamp: confirmTimestamp,
      status: 'completed',
    };
    setMessages((prev) => [...prev, confirmMessage]);
  };

  const handleReject = async (approvalId: string) => {
    await approvalService.reject(approvalId, 'User rejected the proposed change via chat.');

    setMessages((prev) =>
      prev.map((msg) => {
        if (msg.pendingApproval?.approval_id === approvalId) {
          return {
            ...msg,
            pendingApproval: {
              ...msg.pendingApproval,
              status: 'rejected',
            },
          };
        }
        return msg;
      })
    );

    const rejectTimestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const rejectMessage: ChatMessage = {
      id: `system-${Date.now()}`,
      role: 'assistant',
      content: '**Action Cancelled:** Plan change rejected. Your existing schedule remains unchanged.',
      timestamp: rejectTimestamp,
      status: 'completed',
    };
    setMessages((prev) => [...prev, rejectMessage]);
  };

  const handleRetry = () => {
    if (lastFailedMessage) {
      handleSendMessage(lastFailedMessage);
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-4)',
        height: 'calc(100vh - var(--header-height) - 3.5rem)',
        maxWidth: '1000px',
        margin: '0 auto',
        width: '100%',
      }}
    >
      {/* 1. Header Bar */}
      <ChatHeader
        onNewConversation={handleNewConversation}
        isReady={isReady}
        hasMessages={messages.length > 0}
      />

      {/* 2. Messages Viewport */}
      <Card
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          padding: 0,
        }}
      >
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: 'var(--space-6)',
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          {messages.length === 0 ? (
            <ChatEmptyState
              onSelectSuggestion={handleSendMessage}
              disabled={isLoading}
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100%' }}>
              {messages.map((msg) => (
                <ChatMessageItem
                  key={msg.id}
                  message={msg}
                  onApprove={handleApprove}
                  onReject={handleReject}
                  onRetry={msg.isError ? handleRetry : undefined}
                />
              ))}

              {isLoading && <ThinkingIndicator />}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* 3. Global Error Alert if Last Request Failed */}
        {error && !messages.some((m) => m.isError) && (
          <div
            style={{
              padding: 'var(--space-3) var(--space-6)',
              backgroundColor: 'var(--color-danger-bg)',
              borderTop: '1px solid var(--color-danger-border)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '1rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--color-danger)', fontSize: '0.85rem' }}>
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
            {lastFailedMessage && (
              <Button variant="ghost" size="sm" icon={<RefreshCw size={13} />} onClick={handleRetry} style={{ color: 'var(--color-danger)' }}>
                Retry
              </Button>
            )}
          </div>
        )}

        {/* 4. Composer Input */}
        <div style={{ padding: 'var(--space-4)', borderTop: '1px solid var(--border-color)', backgroundColor: 'var(--bg-surface)' }}>
          <ChatComposer
            onSendMessage={handleSendMessage}
            isLoading={isLoading}
          />
        </div>
      </Card>
    </div>
  );
};
