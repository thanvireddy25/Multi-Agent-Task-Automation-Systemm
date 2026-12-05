import React, { useState, useEffect } from 'react';
import { Activity, CheckCircle, AlertTriangle, Users, Cpu, Clock, Plus, ArrowRight } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../utils/api';

export default function Dashboard({ onNavigateNewTask, onSelectTask }) {
  const { user } = useAuth();
  const [stats, setStats] = useState({
    activeTasks: 0,
    completedTasks: 0,
    failedTasks: 0,
    activeAgents: 0,
    totalExecutions: 0,
    avgExecutionTime: 0.0
  });
  const [recentTasks, setRecentTasks] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchDashboardData();
  }, [user?.id]);

  const fetchDashboardData = async () => {
    setLoading(true);
    try {
      const [tasksRes, agentsRes] = await Promise.all([
        apiFetch('/api/tasks?limit=50').then((r) => (r.ok ? r.json() : { tasks: [] })).catch(() => ({ tasks: [] })),
        apiFetch('/api/agents').then((r) => (r.ok ? r.json() : { agents: [] })).catch(() => ({ agents: [] }))
      ]);

      const tasks = tasksRes.tasks || [];
      const agents = agentsRes.agents || [];

      const activeCount = tasks.filter((t) => t.status === 'RUNNING').length;
      const completedCount = tasks.filter((t) => t.status === 'COMPLETED').length;
      const failedCount = tasks.filter((t) => t.status === 'FAILED' || t.status === 'BUDGET_EXCEEDED').length;

      const activeAgentsCount = agents.filter(
        (a) => a.status === 'RUNNING' || a.status === 'INITIALIZED' || a.state === 'RUNNING'
      ).length;

      const completedDurations = tasks
        .filter((t) => t.duration_sec && t.duration_sec > 0)
        .map((t) => t.duration_sec);

      const avgDuration =
        completedDurations.length > 0
          ? completedDurations.reduce((a, b) => a + b, 0) / completedDurations.length
          : 0.0;

      setStats({
        activeTasks: activeCount,
        completedTasks: completedCount,
        failedTasks: failedCount,
        activeAgents: activeAgentsCount,
        totalExecutions: tasks.length,
        avgExecutionTime: roundTwo(avgDuration)
      });

      setRecentTasks(tasks.slice(0, 8));
    } catch (err) {
      console.error('Failed to load dashboard statistics:', err);
    } finally {
      setLoading(false);
    }
  };

  const roundTwo = (num) => Math.round((num + Number.EPSILON) * 100) / 100;

  return (
    <div className="dashboard-container" style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', width: '100%', overflowY: 'auto' }}>
      {/* Personalized Hero Band / Control Header */}
      <div className="glass-card" style={{ padding: '1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, color: 'var(--ink)' }}>
            Welcome back, {user?.full_name || 'User'}
          </h2>
          <p style={{ fontSize: '0.85rem', color: 'var(--muted-text)', marginTop: '0.2rem' }}>
            Your personal multi-agent workspace with isolated task history and AI memory.
          </p>
        </div>
        <button className="btn-primary" onClick={onNavigateNewTask}>
          <Plus size={16} /> New Task Execution
        </button>
      </div>

      {/* Metrics Row (Airtable Sober Stat Cards) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem' }}>
        <MetricCard title="Active Tasks" value={stats.activeTasks} icon={Activity} color="var(--ink)" />
        <MetricCard title="Completed Tasks" value={stats.completedTasks} icon={CheckCircle} color="var(--success-color)" />
        <MetricCard title="Failed / Exceeded" value={stats.failedTasks} icon={AlertTriangle} color="var(--signature-coral)" />
        <MetricCard title="Active Workers" value={stats.activeAgents} icon={Users} color="var(--ink)" />
        <MetricCard title="Total Executions" value={stats.totalExecutions} icon={Cpu} color="var(--ink)" />
        <MetricCard title="Avg Execution Time" value={`${stats.avgExecutionTime}s`} icon={Clock} color="var(--ink)" />
      </div>

      {/* Recent Executions Table */}
      <div className="glass-card" style={{ padding: '1.25rem' }}>
        <h3 style={{ fontSize: '0.95rem', fontWeight: 500, marginBottom: '0.85rem', color: 'var(--ink)' }}>
          Your Recent Task Executions
        </h3>

        {loading ? (
          <p style={{ fontSize: '0.82rem', color: 'var(--muted-text)' }}>Loading execution records...</p>
        ) : recentTasks.length === 0 ? (
          <p style={{ fontSize: '0.82rem', color: 'var(--muted-text)' }}>No task executions recorded yet for your account.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Task ID</th>
                <th>Query</th>
                <th>Status</th>
                <th>Duration</th>
                <th>Tokens</th>
                <th>Cost</th>
                <th style={{ textAlign: 'right' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {recentTasks.map((t) => (
                <tr key={t.id}>
                  <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 500, color: 'var(--ink)' }}>
                    {t.id}
                  </td>
                  <td style={{ maxWidth: '300px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {t.question}
                  </td>
                  <td>
                    <span className={`status-pill ${t.status?.toLowerCase()}`}>{t.status}</span>
                  </td>
                  <td>{t.duration_sec ? `${roundTwo(t.duration_sec)}s` : '-'}</td>
                  <td>{t.total_tokens || 0}</td>
                  <td>${(t.estimated_cost || 0).toFixed(4)}</td>
                  <td style={{ textAlign: 'right' }}>
                    <button
                      className="btn-secondary"
                      style={{
                        padding: '0.2rem 0.6rem',
                        fontSize: '0.75rem'
                      }}
                      onClick={() => onSelectTask(t.id)}
                    >
                      View <ArrowRight size={12} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function MetricCard({ title, value, icon: Icon, color }) {
  return (
    <div className="glass-card" style={{ padding: '1rem', display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
      <div style={{ width: '36px', height: '36px', borderRadius: 'var(--radius-sm)', background: 'var(--surface-soft)', border: '1px solid var(--hairline)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Icon size={18} color={color} />
      </div>
      <div>
        <div style={{ fontSize: '0.75rem', color: 'var(--muted-text)', fontWeight: 500 }}>{title}</div>
        <div style={{ fontSize: '1.2rem', fontWeight: 600, color: 'var(--ink)', marginTop: '0.05rem', fontFamily: 'var(--font-mono)' }}>{value}</div>
      </div>
    </div>
  );
}
