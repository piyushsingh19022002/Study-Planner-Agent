import React, { useState, useEffect, useCallback } from 'react';
import type { ApprovalDetail } from '../types';
import { approvalService } from '../services';
import {
  ApprovalHeader,
  ApprovalCard,
  RejectModal,
  ApprovalEmptyState,
  type ApprovalFilterType,
} from '../components/approvals';
import { Button } from '../components/common/Button';
import { AlertCircle, RefreshCw, CheckCircle2 } from 'lucide-react';

export const ApprovalsPage: React.FC = () => {
  const [approvals, setApprovals] = useState<ApprovalDetail[]>([]);
  const [currentFilter, setCurrentFilter] = useState<ApprovalFilterType>('all');
  const [isLoading, setIsLoading] = useState(true);
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [rejectModalId, setRejectModalId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const loadApprovals = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const res = await approvalService.listApprovals();
      if (res && res.success) {
        setApprovals(res.approvals || []);
      } else {
        setError('Unable to load approvals from backend.');
      }
    } catch (err: any) {
      console.error('Error loading approvals:', err);
      setError(err?.message || 'Failed to fetch approval requests from backend.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadApprovals();
  }, [loadApprovals]);

  const handleApprove = async (approvalId: string) => {
    setProcessingId(approvalId);
    try {
      const res = await approvalService.approve(approvalId);
      setToastMessage(res.message || 'Plan approved successfully.');
      setTimeout(() => setToastMessage(null), 4000);
      await loadApprovals();
    } catch (err: any) {
      setError(err?.message || 'Failed to approve the plan.');
    } finally {
      setProcessingId(null);
    }
  };

  const handleRejectConfirm = async (approvalId: string, reason?: string) => {
    setProcessingId(approvalId);
    try {
      const res = await approvalService.reject(approvalId, reason);
      setToastMessage(res.message || 'Plan rejected successfully.');
      setTimeout(() => setToastMessage(null), 4000);
      await loadApprovals();
    } catch (err: any) {
      setError(err?.message || 'Failed to reject the plan.');
    } finally {
      setProcessingId(null);
    }
  };

  // Filter approvals
  const filteredApprovals = approvals.filter((a) => {
    if (currentFilter === 'reschedule') {
      return a.action_type === 'reschedule_session';
    }
    if (currentFilter === 'other') {
      return a.action_type !== 'reschedule_session';
    }
    return true;
  });

  const pendingApprovalsCount = approvals.filter(
    (a) => a.status.toLowerCase() === 'pending'
  ).length;

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-6)',
        maxWidth: '960px',
        margin: '0 auto',
        width: '100%',
        animation: 'fadeIn var(--transition-normal) forwards',
      }}
    >
      {/* 1. Header Banner & Filter */}
      <ApprovalHeader
        totalPending={pendingApprovalsCount}
        currentFilter={currentFilter}
        onFilterChange={setCurrentFilter}
        onRefresh={loadApprovals}
        isLoading={isLoading}
      />

      {/* 2. Success Toast Notification */}
      {toastMessage && (
        <div
          style={{
            padding: 'var(--space-3) var(--space-5)',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--color-success-bg)',
            border: '1px solid var(--color-success-border)',
            color: 'var(--color-success)',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            animation: 'fadeIn var(--transition-fast) forwards',
          }}
        >
          <CheckCircle2 size={18} />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* 3. Error Alert View */}
      {error && !isLoading && (
        <div
          style={{
            padding: 'var(--space-4) var(--space-5)',
            borderRadius: 'var(--radius-md)',
            backgroundColor: 'var(--color-danger-bg)',
            border: '1px solid var(--color-danger-border)',
            color: 'var(--color-danger)',
            fontSize: '0.9rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            icon={<RefreshCw size={14} />}
            onClick={loadApprovals}
            style={{ color: 'var(--color-danger)' }}
          >
            Retry
          </Button>
        </div>
      )}

      {/* 4. Approvals List */}
      {isLoading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', padding: '1rem 0' }}>
          {[1, 2].map((i) => (
            <div
              key={i}
              style={{
                height: '180px',
                borderRadius: 'var(--radius-lg)',
                backgroundColor: 'var(--bg-surface)',
                opacity: 0.6,
              }}
            />
          ))}
        </div>
      ) : approvals.length === 0 ? (
        <ApprovalEmptyState />
      ) : filteredApprovals.length === 0 ? (
        <div style={{ padding: '2.5rem 1rem', textAlign: 'center', color: 'var(--text-muted)' }}>
          <p style={{ margin: 0, fontSize: '0.925rem' }}>
            No approvals match the selected filter.
          </p>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setCurrentFilter('all')}
            style={{ marginTop: '0.75rem' }}
          >
            Clear Filters
          </Button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          {filteredApprovals.map((approval) => (
            <ApprovalCard
              key={approval.approval_id}
              approval={approval}
              onApprove={handleApprove}
              onRejectClick={(id) => setRejectModalId(id)}
              isProcessing={processingId === approval.approval_id}
            />
          ))}
        </div>
      )}

      {/* 5. Rejection Confirmation Modal */}
      <RejectModal
        isOpen={Boolean(rejectModalId)}
        approvalId={rejectModalId}
        onClose={() => setRejectModalId(null)}
        onConfirm={handleRejectConfirm}
        isLoading={processingId === rejectModalId}
      />
    </div>
  );
};
