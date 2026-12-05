import React, { useEffect, useState } from 'react';
import { Users, Cpu, Wrench, Clock, Search, Shield, Filter } from 'lucide-react';
import { apiFetch } from '../utils/api';

export default function AgentMonitor() {
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  useEffect(() => {
    fetchAgents();
    const interval = setInterval(fetchAgents, 3000);
    return () => clearInterval(interval);
  }, []);

  const fetchAgents = async () => {
    try {
      const res = await apiFetch('/api/agents');
      if (res.ok) {
        const data = await res.json();
        setAgents(data.agents || []);
      }
    } catch (err) {
      console.error('Failed to fetch agents telemetry:', err);
    } finally {
      setLoading(false);
    }
  };

  const filteredAgents = agents.filter((ag) => {
    const wId = ag.worker_id || ag.name || '';
    const role = ag.role || '';
    const task = ag.task_description || ag.task || ag.instructions || '';
    const status = ag.status || ag.state || '';

    const matchesSearch =
      wId.toLowerCase().includes(searchTerm.toLowerCase()) ||
      role.toLowerCase().includes(searchTerm.toLowerCase()) ||
      task.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesStatus = statusFilter === 'ALL' || status.toUpperCase() === statusFilter.toUpperCase();

    return matchesSearch && matchesStatus;
  });

  return (
    <div className="glass-card" style={{ padding: '1.25rem', height: '100%', overflowY: 'auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Users size={20} color="var(--ink)" />
          <div>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 600, color: 'var(--text-main)' }}>
              Ephemeral Worker Agent Lifecycle Monitor
            </h3>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              Track active, completed, and retired worker agents instantiated dynamically across execution DAGs.
            </p>
          </div>
        </div>

        {/* Filter Controls */}
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          <div style={{ position: 'relative' }}>
            <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              type="text"
              placeholder="Search ID, role, task..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{
                background: '#ffffff',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                padding: '0.35rem 0.6rem 0.35rem 2rem',
                color: 'var(--text-main)',
                fontSize: '0.8rem',
                outline: 'none',
                width: '200px'
              }}
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{
              background: '#ffffff',
              border: '1px solid var(--border-color)',
              color: 'var(--text-main)',
              padding: '0.35rem 0.6rem',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.8rem',
              outline: 'none'
            }}
          >
            <option value="ALL">All Statuses</option>
            <option value="RUNNING">RUNNING</option>
            <option value="COMPLETED">COMPLETED</option>
            <option value="FAILED">FAILED</option>
            <option value="RETIRED">RETIRED</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>Loading agent lifecycle records...</div>
      ) : filteredAgents.length === 0 ? (
        <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>
          No dynamic worker agents matched the filter. Run a task to instantiate workers.
        </div>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Worker ID</th>
              <th>Role</th>
              <th>Task / Subtask Prompt</th>
              <th>Status</th>
              <th>Model</th>
              <th>Tools</th>
              <th>Exec Time</th>
              <th>Tokens</th>
            </tr>
          </thead>
          <tbody>
            {filteredAgents.map((ag, idx) => {
              const wId = ag.worker_id || ag.name || `worker_${idx}`;
              const role = ag.role || 'General Worker';
              const taskDesc = ag.task_description || ag.task || ag.instructions || 'N/A';
              const status = ag.status || ag.state || 'CREATED';
              const model = ag.model || 'gemini-3.5-flash-lite';
              const toolsList = Array.isArray(ag.tools) ? ag.tools : [];
              const execTime = ag.execution_time ? `${ag.execution_time.toFixed(2)}s` : '0.00s';
              const tokens = ag.token_usage || 0;

              return (
                <tr key={wId}>
                  <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 600, color: 'var(--text-main)' }}>
                    {wId}
                  </td>
                  <td>
                    <span style={{ fontWeight: 600, color: 'var(--text-main)' }}>{role}</span>
                  </td>
                  <td style={{ maxWidth: '280px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {taskDesc}
                  </td>
                  <td>
                    <span className={`status-pill ${status.toLowerCase()}`}>{status}</span>
                  </td>
                  <td>
                    <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{model}</span>
                  </td>
                  <td>
                    {toolsList.length === 0 ? (
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>None</span>
                    ) : (
                      <div style={{ display: 'flex', gap: '0.25rem', flexWrap: 'wrap' }}>
                        {toolsList.map((t, i) => (
                          <span
                            key={i}
                            style={{
                              background: '#f3f4f6',
                              border: '1px solid #e5e7eb',
                              color: '#111111',
                              borderRadius: 'var(--radius-sm)',
                              padding: '0.1rem 0.35rem',
                              fontSize: '0.7rem',
                              fontWeight: 500
                            }}
                          >
                            {typeof t === 'string' ? t : t.name}
                          </span>
                        ))}
                      </div>
                    )}
                  </td>
                  <td>{execTime}</td>
                  <td>{tokens}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
