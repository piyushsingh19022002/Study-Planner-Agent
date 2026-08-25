import React from 'react';
import { Bot, Send, Sparkles } from 'lucide-react';
import { Card } from '../components/common/Card';
import { Button } from '../components/common/Button';
import { Badge } from '../components/common/Badge';

export const ChatPage: React.FC = () => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', height: 'calc(100vh - var(--header-height) - 4rem)' }}>
      {/* Top Header Card */}
      <Card>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-2)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div
              style={{
                width: '40px',
                height: '40px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-primary-50)',
                color: 'var(--color-primary-600)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Bot size={24} />
            </div>
            <div>
              <h3 style={{ margin: 0 }}>Autonomous Study Agent</h3>
              <p style={{ margin: 0, fontSize: '0.825rem', color: 'var(--text-muted)' }}>
                Powered by Plan-Act-Observe loop with Human-in-the-loop safety
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <Badge variant="primary" dot>Groq / Ollama</Badge>
            <Badge variant="success">Deterministic Tools</Badge>
          </div>
        </div>
      </Card>

      {/* Main Conversation Container (Empty State Placeholder) */}
      <Card style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        <div
          style={{
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 'var(--space-6)',
            textAlign: 'center',
            gap: 'var(--space-4)',
          }}
        >
          <div
            style={{
              width: '64px',
              height: '64px',
              borderRadius: 'var(--radius-full)',
              backgroundColor: 'var(--color-primary-50)',
              color: 'var(--color-primary-600)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Sparkles size={32} />
          </div>

          <h2 style={{ fontSize: '1.35rem', margin: 0 }}>
            How can I help you study today?
          </h2>

          <p style={{ maxWidth: '520px', color: 'var(--text-secondary)', fontSize: '0.925rem' }}>
            I can schedule your upcoming assignments, resolve timetable clashes, remember your preferred study hours, and request confirmation before moving your sessions.
          </p>

          {/* Example prompt pills (placeholder disabled) */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', justifyContent: 'center', maxWidth: '640px', marginTop: 'var(--space-2)' }}>
            {[
              'Schedule DSA study tomorrow for 2 hours',
              'I have DBMS exam on Friday, plan my week',
              'Move my 6 PM DSA session to 8 PM',
              'I prefer studying in the evening after 6 PM',
            ].map((promptText, i) => (
              <div
                key={i}
                style={{
                  padding: '0.45rem 0.85rem',
                  borderRadius: 'var(--radius-full)',
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-color)',
                  fontSize: '0.825rem',
                  color: 'var(--text-secondary)',
                  cursor: 'not-allowed',
                  opacity: 0.8,
                }}
                title="Interactive chat prompt (Commit 21)"
              >
                "{promptText}"
              </div>
            ))}
          </div>
        </div>

        {/* Message Input Bar (Placeholder disabled for Commit 20) */}
        <div
          style={{
            padding: 'var(--space-4)',
            borderTop: '1px solid var(--border-color)',
            backgroundColor: 'var(--bg-surface)',
            borderRadius: '0 0 var(--radius-lg) var(--radius-lg)',
          }}
        >
          <div style={{ display: 'flex', gap: '0.75rem' }}>
            <input
              type="text"
              disabled
              placeholder="Ask the Study Planner Agent... (Full chat interactive in Commit 21)"
              style={{
                flex: 1,
                padding: '0.65rem 1rem',
                backgroundColor: 'var(--bg-input)',
                color: 'var(--text-primary)',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-md)',
                outline: 'none',
                opacity: 0.65,
                cursor: 'not-allowed',
              }}
            />
            <Button variant="primary" disabled icon={<Send size={16} />} title="Send disabled in Commit 20 foundation">
              Send
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
};
