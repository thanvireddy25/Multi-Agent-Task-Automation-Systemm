import React, { useEffect, useState } from 'react';
import { History, CheckCircle, AlertTriangle, Clock, Search, ArrowRight, Eye, RefreshCw } from 'lucide-react';
import { apiFetch } from '../utils/api';

export default function TaskHistory({ onSelectTask }) {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  useEffect(() => {
    fetchTaskHistory();
  }, []);

  const fetchTaskHistory = async () => {
    setLoading(true);
    try {
      const res = await apiFetch('/api/tasks?limit=100');
      if (res.ok) {
        const data = await res.json();
        setTasks(data.tasks || []);
      }
    } catch (err) {
      console.error('Failed to load task history:', err);
    } finally {
      setLoading(false);
    }
  };

  const filteredTasks = tasks.filter((t) => {
    const q = t.question || '';
    const id = t.id || '';
    const status = t.status || '';

    const matchesSearch =
      q.toLowerCase().includes(searchTerm.toLowerCase()) ||
      id.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesStatus = statusFilter === 'ALL' || status.toUpperCase() === statusFilter.toUpperCase();

    return matchesSearch && matchesStatus;
  });

  return (
    <div className="glass-card" style={{ padding: '1.25rem', height: '100%', overflowY: 'auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <History size={20} color="var(--ink)" />
          <div>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 600, color: 'var(--text-main)' }}>
              Persistent Task Execution History
            </h3>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              SQLite persistent database logs of all past dynamic agent executions.
            </p>
          </div>
        </div>

        {/* Filter Controls */}
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          <button
            onClick={fetchTaskHistory}
            style={{
              background: 'transparent',
              border: '1px solid var(--border-color)',
              color: 'var(--text-muted)',
              padding: '0.4rem 0.6rem',
              borderRadius: '8px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.3rem',
              fontSize: '0.8rem'
            }}
          >
            <RefreshCw size={13} /> Refresh
          </button>

          <div style={{ position: 'relative' }}>
            <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              type="text"
              placeholder="Search prompt or ID..."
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
            <option value="COMPLETED">COMPLETED</option>
            <option value="RUNNING">RUNNING</option>
            <option value="FAILED">FAILED</option>
            <option value="BUDGET_EXCEEDED">BUDGET_EXCEEDED</option>
            <option value="STOPPED">STOPPED</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>Loading persistent SQLite history records...</div>
      ) : filteredTasks.length === 0 ? (
        <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>
          No persistent historical tasks matched the search criteria.
        </div>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Task ID</th>
              <th>Start Time</th>
              <th>Prompt Query</th>
              <th>Status</th>
              <th>Workers</th>
              <th>Rounds</th>
              <th>Duration</th>
              <th>Tokens</th>
              <th>Est. Cost</th>
              <th style={{ textAlign: 'right' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredTasks.map((t) => {
              const formattedTime = t.created_at ? new Date(t.created_at * 1000).toLocaleString() : 'N/A';
              const duration = t.duration_sec ? `${t.duration_sec.toFixed(2)}s` : '-';
              const workerCount = t.worker_count || 1;
              const rounds = t.rounds || 1;
              const cost = t.estimated_cost ? `$${t.estimated_cost.toFixed(4)}` : '$0.0000';

              return (
                <tr key={t.id}>
                  <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 600, color: 'var(--text-main)' }}>
                    {t.id}
                  </td>
                  <td style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{formattedTime}</td>
                  <td style={{ maxWidth: '300px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {t.question}
                  </td>
                  <td>
                    <span className={`status-pill ${t.status?.toLowerCase()}`}>{t.status}</span>
                  </td>
                  <td>{workerCount}</td>
                  <td>{rounds}</td>
                  <td>{duration}</td>
                  <td>{t.total_tokens || 0}</td>
                  <td>{cost}</td>
                  <td style={{ textAlign: 'right' }}>
                    <button
                      className="btn-secondary"
                      style={{
                        padding: '0.25rem 0.6rem',
                        fontSize: '0.78rem'
                      }}
                      onClick={() => onSelectTask && onSelectTask(t)}
                    >
                      <Eye size={13} /> Details
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
