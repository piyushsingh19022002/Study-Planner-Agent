import React, { useState, useEffect, useCallback } from 'react';
import type { SessionDetail, TaskDetail, ApprovalDetail } from '../types';
import { scheduleService, taskService, approvalService } from '../services';
import {
  DashboardHeader,
  SummaryCardsGrid,
  TodayScheduleSection,
  UpcomingTasksSection,
  QuickActionsCard,
  PendingApprovalsAlert,
  AgentCtaBanner,
} from '../components/dashboard';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { Button } from '../components/common/Button';

export const DashboardPage: React.FC = () => {
  const [sessions, setSessions] = useState<SessionDetail[]>([]);
  const [tasks, setTasks] = useState<TaskDetail[]>([]);
  const [approvals, setApprovals] = useState<ApprovalDetail[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboardData = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    // Get today's date in YYYY-MM-DD
    const today = new Date();
    const year = today.getFullYear();
    const month = String(today.getMonth() + 1).padStart(2, '0');
    const day = String(today.getDate()).padStart(2, '0');
    const todayIso = `${year}-${month}-${day}`;

    try {
      const [schedRes, taskRes, appRes] = await Promise.allSettled([
        scheduleService.getSchedule(todayIso),
        taskService.listTasks(),
        approvalService.listApprovals(),
      ]);

      // 1. Process Schedule
      if (schedRes.status === 'fulfilled' && schedRes.value.success) {
        setSessions(schedRes.value.sessions || []);
      } else {
        console.warn('Could not load schedule:', schedRes);
      }

      // 2. Process Tasks
      if (taskRes.status === 'fulfilled' && taskRes.value.success) {
        setTasks(taskRes.value.tasks || []);
      } else {
        console.warn('Could not load tasks:', taskRes);
      }

      // 3. Process Approvals
      if (appRes.status === 'fulfilled' && appRes.value.success) {
        setApprovals(appRes.value.approvals || []);
      } else {
        console.warn('Could not load approvals:', appRes);
      }

      // Check if all failed
      if (
        schedRes.status === 'rejected' &&
        taskRes.status === 'rejected' &&
        appRes.status === 'rejected'
      ) {
        setError('Unable to reach the Study Planner backend. Please ensure the server is running on http://localhost:8000.');
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to load study dashboard data.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboardData();
  }, [loadDashboardData]);

  // Derived metrics
  const totalStudyHours = sessions.reduce((sum, s) => sum + (s.hours || 0), 0);
  const pendingApprovalsCount = approvals.filter((a) => a.status === 'pending').length;

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 'var(--space-6)',
        animation: 'fadeIn var(--transition-normal) forwards',
      }}
    >
      {/* 1. Dashboard Header */}
      <DashboardHeader
        onRefresh={loadDashboardData}
        isLoading={isLoading}
      />

      {/* 2. Global Error Banner if Backend is Unreachable */}
      {error && (
        <div
          style={{
            borderRadius: 'var(--radius-lg)',
            backgroundColor: 'var(--color-danger-bg)',
            border: '1px solid var(--color-danger-border)',
            padding: 'var(--space-4) var(--space-6)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
            color: 'var(--color-danger)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem' }}>
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            icon={<RefreshCw size={14} />}
            onClick={loadDashboardData}
            style={{ color: 'var(--color-danger)' }}
          >
            Retry
          </Button>
        </div>
      )}

      {/* 3. Pending Approvals Alert Banner */}
      <PendingApprovalsAlert count={pendingApprovalsCount} />

      {/* 4. Top Metric Summary Cards */}
      <SummaryCardsGrid
        studyHours={totalStudyHours}
        sessionsCount={sessions.length}
        tasksCount={tasks.length}
        approvalsCount={pendingApprovalsCount}
        isLoading={isLoading}
      />

      {/* 5. Main Grid: Today's Plan (Left) + Tasks & Quick Actions (Right) */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
          gap: 'var(--space-6)',
          alignItems: 'start',
        }}
      >
        {/* Left Column: Today's Schedule Timeline */}
        <TodayScheduleSection
          sessions={sessions}
          isLoading={isLoading}
        />

        {/* Right Column: Upcoming Tasks & Quick Navigation */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
          <UpcomingTasksSection
            tasks={tasks}
            isLoading={isLoading}
          />

          <QuickActionsCard />
        </div>
      </div>

      {/* 6. AI Agent Callout Banner */}
      <AgentCtaBanner />
    </div>
  );
};
