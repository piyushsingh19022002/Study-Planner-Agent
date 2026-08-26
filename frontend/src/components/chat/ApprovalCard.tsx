import React, { useState } from 'react';
import { ShieldAlert, Check, X, ArrowRight, Clock, AlertTriangle, CheckCircle2 } from 'lucide-react';
import type { ApprovalDetail } from '../../types';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';

interface ApprovalCardProps {
  approval: ApprovalDetail;
  onApprove: (approvalId: string) => Promise<void>;
  onReject: (approvalId: string) => Promise<void>;
}

export const ApprovalCard: React.FC<ApprovalCardProps> = ({
  approval,
  onApprove,
  onReject,
}) => {
  const [isProcessing, setIsProcessing] = useState(false);
  const [currentStatus, setCurrentStatus] = useState<string>(approval.status || 'pending');
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  const action = approval.proposed_action || {};
  const taskName = action.task_name || action.task || 'Study Session';
  const oldTime = action.old_start_time || action.current_time;
  const newTime = action.new_start_time || action.start_time;

  const handleApprove = async () => {
    try {
      setIsProcessing(true);
      await onApprove(approval.approval_id);
      setCurrentStatus('executed');
      setFeedbackMessage('Modification approved and applied to your schedule.');
    } catch (err: any) {
      setFeedbackMessage(err?.message || 'Approval failed. Please try again.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleReject = async () => {
    try {
      setIsProcessing(true);
      await onReject(approval.approval_id);
      setCurrentStatus('rejected');
      setFeedbackMessage('Modification rejected. Existing schedule preserved.');
    } catch (err: any) {
      setFeedbackMessage(err?.message || 'Rejection failed. Please try again.');
    } finally {
      setIsProcessing(false);
    }
  };

  const isPending = currentStatus === 'pending';

  return (
    <div
      style={{
        marginTop: '0.75rem',
        borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--color-warning-border)',
        backgroundColor: 'rgba(245, 158, 11, 0.06)',
        padding: 'var(--space-5)',
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-3)',
      }}
    >
      {/* Header with Warning Shield */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <ShieldAlert size={18} style={{ color: 'var(--color-warning)' }} />
          <span style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            Human Approval Required
          </span>
        </div>
        <Badge
          variant={
            currentStatus === 'executed' || currentStatus === 'approved'
              ? 'success'
              : currentStatus === 'rejected'
              ? 'danger'
              : 'warning'
          }
        >
          {currentStatus.toUpperCase()}
        </Badge>
      </div>

      {/* Action Details */}
      <div
        style={{
          padding: 'var(--space-3) var(--space-4)',
          borderRadius: 'var(--radius-md)',
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-color)',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.35rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--text-primary)' }}>
            {taskName}
          </span>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            ID: {approval.approval_id.slice(0, 8)}...
          </span>
        </div>

        {oldTime && newTime ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.2rem' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{oldTime}</span>
            <ArrowRight size={14} style={{ color: 'var(--color-primary-400)' }} />
            <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-primary-400)' }}>
              {newTime}
            </span>
          </div>
        ) : newTime ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.2rem' }}>
            <Clock size={14} style={{ color: 'var(--color-primary-400)' }} />
            <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--color-primary-400)' }}>
              Proposed Time: {newTime}
            </span>
          </div>
        ) : null}

        <p style={{ margin: '0.25rem 0 0 0', fontSize: '0.825rem', color: 'var(--text-secondary)' }}>
          <strong>Reason:</strong> {approval.reason || 'Impactful schedule modification.'}
        </p>
      </div>

      {/* Interactive Action Buttons if Pending */}
      {isPending ? (
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginTop: '0.25rem' }}>
          <Button
            variant="primary"
            size="sm"
            icon={<Check size={15} />}
            loading={isProcessing}
            disabled={isProcessing}
            onClick={handleApprove}
          >
            Approve Change
          </Button>

          <Button
            variant="secondary"
            size="sm"
            icon={<X size={15} />}
            disabled={isProcessing}
            onClick={handleReject}
          >
            Reject
          </Button>
        </div>
      ) : (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            fontSize: '0.825rem',
            color: currentStatus === 'rejected' ? 'var(--color-danger)' : 'var(--color-success)',
            fontWeight: 500,
          }}
        >
          {currentStatus === 'rejected' ? <AlertTriangle size={15} /> : <CheckCircle2 size={15} />}
          <span>{feedbackMessage || (currentStatus === 'rejected' ? 'Plan change rejected.' : 'Change approved & applied.')}</span>
        </div>
      )}
    </div>
  );
};
