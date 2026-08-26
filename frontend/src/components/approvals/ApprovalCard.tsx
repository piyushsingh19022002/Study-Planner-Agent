import React, { useState } from 'react';
import { ShieldAlert, Check, X, Clock, Copy, CheckCircle2, MessageSquare } from 'lucide-react';
import type { ApprovalDetail } from '../../types';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';

interface ApprovalCardProps {
  approval: ApprovalDetail;
  onApprove: (approvalId: string) => Promise<void>;
  onRejectClick: (approvalId: string) => void;
  isProcessing?: boolean;
}

export const ApprovalCard: React.FC<ApprovalCardProps> = ({
  approval,
  onApprove,
  onRejectClick,
  isProcessing = false,
}) => {
  const [copiedId, setCopiedId] = useState(false);

  const copyId = () => {
    navigator.clipboard.writeText(approval.approval_id);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 2000);
  };

  const getStatusVariant = (status: string) => {
    switch (status.toLowerCase()) {
      case 'pending':
        return 'warning';
      case 'approved':
      case 'executed':
        return 'success';
      case 'rejected':
      case 'failed':
        return 'danger';
      default:
        return 'neutral';
    }
  };

  const humanizeActionType = (action: string) => {
    return action
      .replace(/_/g, ' ')
      .replace(/\b\w/g, (c) => c.toUpperCase());
  };

  const formattedDate = new Date(approval.created_at).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });

  // Extract readable proposed action content
  const renderProposedAction = () => {
    const pa = approval.proposed_action;
    if (typeof pa === 'string') {
      return <p style={{ margin: 0, fontWeight: 600, fontSize: '0.925rem' }}>{pa}</p>;
    }

    if (pa && typeof pa === 'object') {
      // Check if it has raw_request or details
      const rawReq = pa.raw_request;
      const details = pa.details;

      return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {rawReq && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <MessageSquare size={14} style={{ color: 'var(--color-primary-400)' }} />
              <span style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                "{rawReq}"
              </span>
            </div>
          )}

          {details && (
            <pre
              style={{
                margin: 0,
                fontSize: '0.8rem',
                fontFamily: 'var(--font-mono)',
                backgroundColor: 'var(--bg-card)',
                padding: '0.5rem',
                borderRadius: '4px',
                border: '1px solid var(--border-color)',
                overflowX: 'auto',
                lineHeight: 1.4,
              }}
            >
              <code>
                {typeof details === 'string'
                  ? details
                  : JSON.stringify(details, null, 2)}
              </code>
            </pre>
          )}

          {!rawReq && !details && (
            <pre
              style={{
                margin: 0,
                fontSize: '0.8rem',
                fontFamily: 'var(--font-mono)',
                backgroundColor: 'var(--bg-card)',
                padding: '0.5rem',
                borderRadius: '4px',
                border: '1px solid var(--border-color)',
                overflowX: 'auto',
                lineHeight: 1.4,
              }}
            >
              <code>{JSON.stringify(pa, null, 2)}</code>
            </pre>
          )}
        </div>
      );
    }

    return <p style={{ margin: 0, color: 'var(--text-muted)' }}>No action details specified.</p>;
  };

  const isPending = approval.status.toLowerCase() === 'pending';

  return (
    <div
      style={{
        borderRadius: 'var(--radius-lg)',
        backgroundColor: 'var(--bg-card)',
        border: '1px solid',
        borderColor: isPending ? 'var(--color-warning-border)' : 'var(--border-color)',
        boxShadow: isPending ? 'var(--shadow-md)' : 'var(--shadow-sm)',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        transition: 'all var(--transition-fast)',
      }}
    >
      {/* Top Bar: Action Type & Status */}
      <div
        style={{
          padding: 'var(--space-4) var(--space-6)',
          backgroundColor: isPending ? 'rgba(245, 158, 11, 0.05)' : 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-color)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '0.5rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <ShieldAlert
            size={18}
            style={{ color: isPending ? 'var(--color-warning)' : 'var(--text-muted)' }}
          />
          <span style={{ fontWeight: 800, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            {humanizeActionType(approval.action_type)}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Badge variant={getStatusVariant(approval.status)}>
            {approval.status.toUpperCase()}
          </Badge>
        </div>
      </div>

      {/* Main Body */}
      <div style={{ padding: 'var(--space-6)', display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
        {/* Reason Alert Callout */}
        <div
          style={{
            padding: 'var(--space-3) var(--space-4)',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border-color)',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.5rem',
            fontSize: '0.875rem',
            color: 'var(--text-secondary)',
          }}
        >
          <span style={{ fontWeight: 700, color: 'var(--text-primary)', flexShrink: 0 }}>Reason:</span>
          <span>{approval.reason}</span>
        </div>

        {/* Proposed Action Preview */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          <span style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
            Proposed Modification
          </span>
          <div
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-color)',
            }}
          >
            {renderProposedAction()}
          </div>
        </div>

        {/* Metadata Footer */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.5rem',
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
            paddingTop: 'var(--space-2)',
            borderTop: '1px solid var(--border-color)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
              <Clock size={12} />
              Created {formattedDate}
            </span>
            <span>•</span>
            <span>Requested by: {approval.requested_by}</span>
          </div>

          <button
            type="button"
            onClick={copyId}
            style={{
              background: 'none',
              border: 'none',
              padding: 0,
              fontSize: '0.725rem',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.25rem',
              fontFamily: 'var(--font-mono)',
            }}
            title="Copy Approval UUID"
          >
            {copiedId ? (
              <CheckCircle2 size={12} style={{ color: 'var(--color-success)' }} />
            ) : (
              <Copy size={12} />
            )}
            <span>{approval.approval_id.slice(0, 8)}...</span>
          </button>
        </div>

        {/* Action Controls (Only active for PENDING) */}
        {isPending && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'flex-end',
              gap: '0.75rem',
              marginTop: 'var(--space-2)',
              paddingTop: 'var(--space-4)',
              borderTop: '1px solid var(--border-color)',
            }}
          >
            <Button
              variant="secondary"
              icon={<X size={15} />}
              onClick={() => onRejectClick(approval.approval_id)}
              disabled={isProcessing}
            >
              Reject Plan
            </Button>

            <Button
              variant="primary"
              icon={<Check size={15} />}
              onClick={() => onApprove(approval.approval_id)}
              loading={isProcessing}
              disabled={isProcessing}
            >
              Approve Plan
            </Button>
          </div>
        )}
      </div>
    </div>
  );
};
