import React from 'react';
import { Brain } from 'lucide-react';
import { Card } from '../common/Card';
import { EmptyState } from '../common/EmptyState';

export const MemoryEmptyState: React.FC = () => {
  return (
    <Card>
      <EmptyState
        icon={Brain}
        title="No persistent memories saved yet"
        description="As you chat with the Study Planner Agent, it will automatically extract and remember your target exams, study time preferences, and daily limits."
        actionText="Teach Preferences in Chat"
        onAction={() => {
          window.location.href = '/chat';
        }}
      />
    </Card>
  );
};
