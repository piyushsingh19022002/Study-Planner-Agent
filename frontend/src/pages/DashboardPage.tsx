import React from 'react';
import {
  Calendar,
  CheckSquare,
  ShieldAlert,
  Bot,
  Clock,
  Sparkles,
  ArrowRight,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';
import { Button } from '../components/common/Button';

export const DashboardPage: React.FC = () => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Hero Welcome Banner */}
      <div
        style={{
          borderRadius: 'var(--radius-lg)',
          background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.15) 0%, rgba(139, 92, 246, 0.08) 100%)',
          border: '1px solid rgba(99, 102, 241, 0.25)',
          padding: 'var(--space-6)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 'var(--space-4)',
        }}
      >
        <div style={{ maxWidth: '600px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
            <Sparkles size={18} style={{ color: 'var(--color-primary-400)' }} />
            <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--color-primary-400)' }}>
              Study Planner Agent Active
            </span>
          </div>
          <h2 style={{ fontSize: '1.45rem', marginBottom: '0.4rem' }}>
            Welcome to your AI Study Control Center
          </h2>
          <p style={{ fontSize: '0.925rem', color: 'var(--text-secondary)' }}>
            Your autonomous agent builds deterministic schedules, resolves bottlenecks, and asks for approval before making impactful changes.
          </p>
        </div>

        <Link to="/chat">
          <Button variant="primary" icon={<Bot size={16} />}>
            Open AI Chat
          </Button>
        </Link>
      </div>

      {/* Metric Cards Row */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: 'var(--space-4)',
        }}
      >
        <Card
          icon={<Clock size={20} />}
          title="Daily Study Target"
          subtitle="Configured capacity"
        >
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
            <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--text-primary)' }}>
              6.0
            </span>
            <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>hours / day</span>
          </div>
        </Card>

        <Card
          icon={<Calendar size={20} />}
          title="Scheduled Sessions"
          subtitle="For today"
        >
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
            <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--text-primary)' }}>
              0
            </span>
            <Badge variant="neutral">Not yet generated</Badge>
          </div>
        </Card>

        <Card
          icon={<CheckSquare size={20} />}
          title="Active Tasks"
          subtitle="In memory"
        >
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
            <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--text-primary)' }}>
              0
            </span>
            <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>pending</span>
          </div>
        </Card>

        <Card
          icon={<ShieldAlert size={20} />}
          title="Pending Approvals"
          subtitle="Human confirmation"
        >
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', marginTop: '0.5rem' }}>
            <span style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--color-success)' }}>
              0
            </span>
            <Badge variant="success">All clear</Badge>
          </div>
        </Card>
      </div>

      {/* Main Grid: Today's Schedule & Quick Action Sections */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))',
          gap: 'var(--space-6)',
        }}
      >
        <Card
          title="Today's Study Plan"
          subtitle="Real-time schedule calculated by the agent"
          action={
            <Link to="/schedule">
              <Button variant="ghost" size="sm" icon={<ArrowRight size={14} />}>
                View Full Schedule
              </Button>
            </Link>
          }
        >
          <EmptyState
            icon={Calendar}
            title="No study sessions scheduled yet"
            description="Ask the AI Study Assistant to schedule your topics or add study tasks to generate today's timetable."
            actionText="Plan Study with AI"
            actionDisabled
          />
        </Card>

        <Card
          title="Recent Task Priorities"
          subtitle="Tasks tracked in planner memory"
          action={
            <Link to="/tasks">
              <Button variant="ghost" size="sm" icon={<ArrowRight size={14} />}>
                Manage Tasks
              </Button>
            </Link>
          }
        >
          <EmptyState
            icon={CheckSquare}
            title="No active tasks in planner memory"
            description="Add assignments, exams, or revision topics to let the agent optimize your workload."
            actionText="Create Task Placeholder"
            actionDisabled
          />
        </Card>
      </div>
    </div>
  );
};
