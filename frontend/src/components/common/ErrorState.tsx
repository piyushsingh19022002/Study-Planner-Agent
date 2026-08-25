import React from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { Button } from './Button';

export interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export const ErrorState: React.FC<ErrorStateProps> = ({
  title = 'Something went wrong',
  message = 'Unable to load your study planner data.',
  onRetry,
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
        border: '1px solid var(--color-danger-border)',
        backgroundColor: 'var(--color-danger-bg)',
        margin: 'var(--space-4) 0',
      }}
    >
      <div
        style={{
          width: '50px',
          height: '50px',
          borderRadius: '50%',
          backgroundColor: 'rgba(239, 68, 68, 0.2)',
          color: 'var(--color-danger)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          marginBottom: 'var(--space-4)',
        }}
      >
        <AlertCircle size={26} />
      </div>
      <h3 style={{ margin: '0 0 var(--space-2) 0', color: 'var(--text-primary)' }}>{title}</h3>
      <p
        style={{
          maxWidth: '440px',
          margin: '0 auto var(--space-6) auto',
          color: 'var(--text-secondary)',
          fontSize: '0.925rem',
        }}
      >
        {message}
      </p>
      {onRetry && (
        <Button
          variant="outline"
          size="sm"
          icon={<RefreshCw size={14} />}
          onClick={onRetry}
        >
          Try Again
        </Button>
      )}
    </div>
  );
};
