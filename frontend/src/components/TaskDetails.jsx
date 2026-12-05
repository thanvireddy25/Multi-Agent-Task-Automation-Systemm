import React, { useEffect, useState } from 'react';
import { ArrowLeft, CheckCircle, Clock, Cpu, Users, Terminal, Network, ShieldCheck, DollarSign, Activity, AlertCircle, Wrench, Calendar, ListFilter } from 'lucide-react';
import DAGVisualizer from './DAGVisualizer';
import LiveLogs from './LiveLogs';
import { apiFetch } from '../utils/api';

export default function TaskDetails({ taskId, onBack }) {
  const [details, setDetails] = useState(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('summary'); // 'summary', 'timeline', 'dag', 'agents', 'logs'

  useEffect(() => {
    if (taskId) {
      fetchTaskDetails();
    }
  }, [taskId]);

  const fetchTaskDetails = async () => {
    setLoading(true);
    try {
      const res = await apiFetch(`/api/tasks/${taskId}`);
      if (res.ok) {
        const data = await res.json();
        setDetails(data);
      }
    } catch (err) {
      console.error('Failed to load task details:', err);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="glass-card" style={{ padding: '2rem', textAlign: 'center', height: '100%', color: 'var(--text-muted)' }}>
        Loading task execution details...
      </div>
    );
  }

  if (!details || !details.task) {
    return (
      <div className="glass-card" style={{ padding: '2rem', textAlign: 'center', height: '100%' }}>
        <p style={{ color: 'var(--crimson-danger)' }}>Task details not found for ID: {taskId}</p>
        <button className="btn-secondary" style={{ marginTop: '1rem' }} onClick={onBack}>
          <ArrowLeft size={16} /> Back to History
        </button>
      </div>
    );
  }

  const task = details.task;
  const dagNodes = details.dag_nodes || [];
  const logs = details.logs || [];
  const agentTraces = details.agent_traces || [];

  const dagGraph = {
    nodes: dagNodes,
    execution_levels: computeLevels(dagNodes)
  };

  function computeLevels(nodesList) {
    if (!nodesList || nodesList.length === 0) return [];
    const lvlMap = {};
    nodesList.forEach((n) => {
      const lvl = n.level !== undefined ? n.level : 0;
      if (!lvlMap[lvl]) lvlMap[lvl] = [];
      lvlMap[lvl].push(n.id);
    });
    return Object.keys(lvlMap).sort((a, b) => a - b).map((k) => lvlMap[k]);
  }

  const startTimeStr = task.created_at ? new Date(task.created_at * 1000).toLocaleString() : 'N/A';
  const endTimeStr = task.completed_at ? new Date(task.completed_at * 1000).toLocaleString() : 'Running / Active';
  const workerCount = task.worker_count || (dagNodes.length > 0 ? dagNodes.length : 1);
  const rounds = task.rounds || 1;
  const toolsUsed = task.tools_used || [];
  const convergenceReason = task.convergence_reason || 'N/A';
  const taskError = task.error || null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', width: '100%', height: '100%', overflowY: 'auto' }}>
      {/* Header Bar */}
      <div className="glass-card" style={{ padding: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
          <button
            onClick={onBack}
            className="btn-secondary"
            style={{
              padding: '0.35rem 0.75rem',
              fontSize: '0.82rem'
            }}
          >
            <ArrowLeft size={15} /> Back to History
          </button>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.9rem', fontWeight: 600, color: '#111111', fontFamily: 'var(--font-mono)' }}>
              {task.id}
            </span>
            <span className={`status-pill ${task.status?.toLowerCase()}`}>{task.status}</span>
          </div>
        </div>

        <h2 style={{ fontSize: '1.15rem', fontWeight: 600, color: 'var(--text-main)', marginBottom: '0.75rem' }}>
          {task.question}
        </h2>

        {/* Telemetry Metrics Metadata Grid */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
            gap: '0.75rem',
            background: '#F8F9FA',
            padding: '1rem',
            borderRadius: '6px',
            border: '1px solid var(--border-color)',
            fontSize: '0.8rem'
          }}
        >
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Start Time</span>
            <strong style={{ color: '#111111' }}>{startTimeStr}</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>End Time</span>
            <strong style={{ color: '#111111' }}>{endTimeStr}</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Duration</span>
            <strong style={{ color: '#111111' }}>{task.duration_sec ? `${task.duration_sec.toFixed(2)}s` : '0s'}</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Worker Count</span>
            <strong style={{ color: '#111111' }}>{workerCount} Workers</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Rounds Executed</span>
            <strong style={{ color: '#111111' }}>{rounds} Rounds</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Token Usage</span>
            <strong style={{ color: '#111111' }}>{task.total_tokens || 0}</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Estimated Cost</span>
            <strong style={{ color: '#111111' }}>${(task.estimated_cost || 0).toFixed(4)}</strong>
          </div>
          <div>
            <span style={{ color: 'var(--text-muted)', display: 'block' }}>Convergence Reason</span>
            <span style={{ color: '#374151', fontSize: '0.75rem' }}>{convergenceReason}</span>
          </div>
        </div>

        {/* Sub-navigation tabs */}
        <div style={{ display: 'flex', gap: '0.5rem', marginTop: '1rem', borderTop: '1px solid var(--border-color)', paddingTop: '0.75rem' }}>
          {[
            { id: 'summary', label: 'Final Answer & Overview' },
            { id: 'timeline', label: 'Execution Timeline' },
            { id: 'dag', label: 'DAG Topology' },
            { id: 'agents', label: 'Agent Traces' },
            { id: 'logs', label: 'Raw Event Logs' }
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              style={{
                background: activeTab === tab.id ? '#F3F4F6' : 'transparent',
                border: activeTab === tab.id ? '1px solid #D1D5DB' : '1px solid transparent',
                color: activeTab === tab.id ? '#111111' : 'var(--text-muted)',
                padding: '0.35rem 0.8rem',
                borderRadius: '6px',
                fontSize: '0.8rem',
                fontWeight: activeTab === tab.id ? 600 : 500,
                cursor: 'pointer'
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* 1. Final Answer & Overview Tab */}
      {activeTab === 'summary' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {taskError && (
            <div className="glass-card" style={{ padding: '1rem', border: '1px solid var(--crimson-danger)', background: '#FEF2F2' }}>
              <h4 style={{ fontSize: '0.9rem', color: 'var(--crimson-danger)', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
                <AlertCircle size={16} /> Execution Error Encountered
              </h4>
              <p style={{ fontSize: '0.85rem', color: '#991B1B' }}>{taskError}</p>
            </div>
          )}

          <div className="glass-card" style={{ padding: '1.25rem' }}>
            <h3 style={{ fontSize: '1rem', color: '#111111', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
              <CheckCircle size={18} color="var(--emerald-success)" /> Synthesized Final Answer
            </h3>

            <div style={{ background: '#F8F9FA', padding: '1.2rem', borderRadius: '6px', border: '1px solid var(--border-color)', fontSize: '0.95rem', color: '#111111', whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>
              {task.final_answer || 'No synthesized answer generated for this task execution.'}
            </div>
          </div>

          {/* Tools Used Section */}
          <div className="glass-card" style={{ padding: '1.25rem' }}>
            <h3 style={{ fontSize: '0.95rem', color: '#111111', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
              <Wrench size={16} color="#6B7280" /> Tools Registered / Utilized
            </h3>
            {toolsUsed.length === 0 ? (
              <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No external tools were required for this query.</span>
            ) : (
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                {toolsUsed.map((t, i) => (
                  <span key={i} style={{ background: '#F3F4F6', border: '1px solid #E5E7EB', color: '#111111', padding: '0.25rem 0.6rem', borderRadius: '6px', fontSize: '0.8rem', fontWeight: 600 }}>
                    {typeof t === 'string' ? t : t.name}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 2. Execution Timeline Tab */}
      {activeTab === 'timeline' && (
        <div className="glass-card" style={{ padding: '1.25rem', height: '100%', overflowY: 'auto' }}>
          <h3 style={{ fontSize: '1rem', color: '#111111', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '1rem' }}>
            <Calendar size={18} color="#6B7280" /> Chronological Task Execution Timeline
          </h3>

          {logs.length === 0 ? (
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No timeline event logs recorded for this task.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', position: 'relative', paddingLeft: '1.5rem', borderLeft: '2px solid var(--border-color)' }}>
              {logs.map((log, idx) => {
                const eventTime = log.timestamp ? new Date(log.timestamp * 1000).toLocaleTimeString() : `Step ${idx + 1}`;
                return (
                  <div key={idx} style={{ position: 'relative' }}>
                    {/* Timeline Node Dot */}
                    <div style={{ position: 'absolute', left: '-1.95rem', top: '0.2rem', width: '12px', height: '12px', borderRadius: '50%', background: '#6B7280', border: '2px solid #FFFFFF' }} />

                    <div style={{ background: '#F8F9FA', border: '1px solid var(--border-color)', borderRadius: '6px', padding: '0.75rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.3rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          <span className="status-pill running" style={{ fontSize: '0.68rem' }}>{log.event_type}</span>
                          <span style={{ fontSize: '0.82rem', fontWeight: 600, color: '#111111' }}>
                            [{log.agent_name || log.who || 'System'}]
                          </span>
                        </div>
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{eventTime}</span>
                      </div>

                      <div style={{ fontSize: '0.85rem', color: '#111111' }}>{log.message || log.text}</div>

                      {log.details && log.details.code && (
                        <pre style={{ background: '#FFFFFF', padding: '0.5rem', border: '1px solid #E5E7EB', borderRadius: '4px', color: '#111111', fontSize: '0.72rem', marginTop: '0.4rem', overflowX: 'auto', fontFamily: 'var(--font-mono)' }}>
                          {log.details.code}
                        </pre>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* 3. DAG Topology Tab */}
      {activeTab === 'dag' && (
        <div style={{ height: '500px' }}>
          <DAGVisualizer dag={dagGraph} />
        </div>
      )}

      {/* 4. Agent Traces Tab */}
      {activeTab === 'agents' && (
        <div className="glass-card" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', color: '#111111', marginBottom: '1rem' }}>
            Worker Agent Execution Traces ({agentTraces.length})
          </h3>
          {agentTraces.length === 0 ? (
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No worker traces recorded for this task.</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Worker Name / ID</th>
                  <th>Role</th>
                  <th>Subtask ID</th>
                  <th>Execution Time</th>
                  <th>Status</th>
                  <th>Result / Error</th>
                </tr>
              </thead>
              <tbody>
                {agentTraces.map((at, idx) => (
                  <tr key={idx}>
                    <td style={{ fontFamily: 'var(--font-mono)', color: '#111111', fontWeight: 500 }}>{at.worker_id || at.agent_name}</td>
                    <td>{at.role || 'Worker'}</td>
                    <td>{at.subtask_id || at.node_id || '-'}</td>
                    <td>{at.duration_sec ? `${at.duration_sec.toFixed(2)}s` : '0s'}</td>
                    <td>
                      <span className={`status-pill ${at.success ? 'completed' : 'failed'}`}>
                        {at.success ? 'SUCCESS' : 'FAILED'}
                      </span>
                    </td>
                    <td style={{ maxWidth: '300px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', fontSize: '0.78rem' }}>
                      {at.result || at.error || '-'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* 5. Raw Execution Logs Tab */}
      {activeTab === 'logs' && (
        <div style={{ height: '450px' }}>
          <LiveLogs logs={logs} />
        </div>
      )}
    </div>
  );
}

