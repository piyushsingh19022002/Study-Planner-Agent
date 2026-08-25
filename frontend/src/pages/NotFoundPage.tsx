import React from 'react';
import { Link } from 'react-router-dom';
import { HelpCircle, ArrowLeft } from 'lucide-react';
import { Button } from '../components/common/Button';

export const NotFoundPage: React.FC = () => {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        minHeight: '60vh',
        textAlign: 'center',
        padding: 'var(--space-8)',
      }}
    >
      <div
        style={{
          width: '72px',
          height: '72px',
          borderRadius: 'var(--radius-full)',
          backgroundColor: 'var(--bg-surface)',
          color: 'var(--color-primary-400)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          marginBottom: 'var(--space-4)',
        }}
      >
        <HelpCircle size={36} />
      </div>

      <h1 style={{ fontSize: '3rem', fontWeight: 800, margin: '0 0 var(--space-2) 0', color: 'var(--color-primary-500)' }}>
        404
      </h1>
      <h2 style={{ fontSize: '1.4rem', margin: '0 0 var(--space-3) 0' }}>
        Page Not Found
      </h2>
      <p style={{ maxWidth: '440px', color: 'var(--text-secondary)', marginBottom: 'var(--space-6)' }}>
        The study planner page you are looking for does not exist or has been moved.
      </p>

      <Link to="/dashboard">
        <Button variant="primary" icon={<ArrowLeft size={16} />}>
          Back to Dashboard
        </Button>
      </Link>
    </div>
  );
};
