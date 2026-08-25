import React from 'react';
import { LucideIcon } from 'lucide-react';
import { Button } from './Button';

export interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  actionText?: string;
  onAction?: () => void;
  actionDisabled?: boolean;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon: Icon,
  title,
  description,
  actionText,
  onAction,
  actionDisabled = false,
}) => {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 'var(--space-10) var(--space-6)',
        textAlign: 'center',
        borderRadius: 'var(--radius-lg)',
        border: '1px dashed var(--border-color)',
        backgroundColor: 'var(--bg-card)',
        margin: 'var(--space-4) 0',
      }}
    >
      <div
        style={{
          width: '56px',
          height: '56px',
          borderRadius: 'var(--radius-full)',
          backgroundColor: 'var(--bg-surface)',
          color: 'var(--color-primary-400)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          marginBottom: 'var(--space-4)',
        }}
      >
        <Icon size={26} />
      </div>
      <h3 style={{ margin: '0 0 var(--space-2) 0', fontSize: '1.15rem' }}>{title}</h3>
      <p
        style={{
          maxWidth: '460px',
          margin: '0 auto var(--space-6) auto',
          color: 'var(--text-secondary)',
          fontSize: '0.925rem',
          lineHeight: 1.5,
        }}
      >
        {description}
      </p>
      {actionText && (
        <Button
          variant="primary"
          onClick={onAction}
          disabled={actionDisabled}
        >
          {actionText}
        </Button>
      )}
    </div>
  );
};
