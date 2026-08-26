import React from 'react';
import { ShieldCheck } from 'lucide-react';
import { Card } from '../common/Card';
import { EmptyState } from '../common/EmptyState';

export const ApprovalEmptyState: React.FC = () => {
  return (
    <Card>
      <EmptyState
        icon={ShieldCheck}
        title="No pending approval requests"
        description="All proposed schedule modifications and agent plans have been reviewed or processed. When the AI agent proposes a disruptive change requiring your consent, it will appear here."
        actionText="Open AI Chat"
        onAction={() => {
          window.location.href = '/chat';
        }}
      />
    </Card>
  );
};
