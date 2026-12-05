import React, { useState, useEffect } from 'react';
import { Network, CheckCircle2, Clock, AlertCircle, PlayCircle, Layers, ArrowRight } from 'lucide-react';
import { apiFetch } from '../utils/api';

export default function DAGVisualizer({ dag: propsDag }) {
  const [dagData, setDagData] = useState(propsDag || null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (propsDag) {
      setDagData(propsDag);
    } else {
      fetchLatestDag();
    }
  }, [propsDag]);

  const fetchLatestDag = async () => {
    setLoading(true);
    try {
      const res = await apiFetch('/api/tasks?limit=1');
      if (!res.ok) return;
      const data = await res.json();
      if (data.tasks && data.tasks.length > 0) {
        const latestId = data.tasks[0].id;
        const dagRes = await apiFetch(`/api/tasks/${latestId}/dag`);
        if (!dagRes.ok) return;
        const dagJson = await dagRes.json();
        if (dagJson.nodes) {
          setDagData({
            nodes: dagJson.nodes,
            execution_levels: computeLevels(dagJson.nodes)
          });
        }
      }
    } catch (err) {
      console.error('Failed to load DAG graph:', err);
    } finally {
      setLoading(false);
    }
  };

  const computeLevels = (nodes) => {
    if (!nodes || nodes.length === 0) return [];
    // Group by level parameter if available, or compute levels
    const levelsMap = {};
    nodes.forEach((n) => {
      const lvl = n.level !== undefined ? n.level : 0;
      if (!levelsMap[lvl]) levelsMap[lvl] = [];
      levelsMap[lvl].push(n.id);
    });
    return Object.keys(levelsMap).sort((a, b) => a - b).map((k) => levelsMap[k]);
  };

  const nodes = dagData?.nodes || [];
  const levels = dagData?.execution_levels || computeLevels(nodes);

  const runningCount = nodes.filter((n) => n.status === 'RUNNING').length;
  const completedCount = nodes.filter((n) => n.status === 'COMPLETED').length;
  const failedCount = nodes.filter((n) => n.status === 'FAILED').length;
  const pendingCount = nodes.filter((n) => n.status === 'PENDING' || !n.status).length;

  if (loading) {
    return (
      <div className="glass-card" style={{ padding: '2rem', textAlign: 'center', height: '100%' }}>
        Loading DAG topology graph...
      </div>
    );
  }

  if (!nodes || nodes.length === 0) {
    return (
      <div className="glass-card" style={{ padding: '2.5rem', textAlign: 'center', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}>
        <Network size={48} color="var(--text-dim)" style={{ marginBottom: '1rem' }} />
        <h3 style={{ color: 'var(--text-muted)', fontWeight: 600 }}>No Active Adaptive DAG Topology</h3>
        <p style={{ fontSize: '0.85rem', color: 'var(--text-dim)', maxWidth: '400px', marginTop: '0.4rem' }}>
          Execute a task prompt to dynamically construct an asynchronous subtask DAG graph.
        </p>
      </div>
    );
  }

  const getStatusBadge = (status) => {
    switch (status) {
      case 'COMPLETED':
        return (
          <span style={{ color: 'var(--emerald-success)', display: 'inline-flex', alignItems: 'center', gap: '0.2rem', fontSize: '0.72rem' }}>
            <CheckCircle2 size={13} /> Completed
          </span>
        );
      case 'RUNNING':
        return (
          <span style={{ color: 'var(--primary-cyan)', display: 'inline-flex', alignItems: 'center', gap: '0.2rem', fontSize: '0.72rem' }}>
            <PlayCircle size={13} /> Running
          </span>
        );
      case 'FAILED':
        return (
          <span style={{ color: 'var(--crimson-danger)', display: 'inline-flex', alignItems: 'center', gap: '0.2rem', fontSize: '0.72rem' }}>
            <AlertCircle size={13} /> Failed
          </span>
        );
      default:
        return (
          <span style={{ color: 'var(--text-dim)', display: 'inline-flex', alignItems: 'center', gap: '0.2rem', fontSize: '0.72rem' }}>
            <Clock size={13} /> Pending
          </span>
        );
    }
  };

  const getBorderColor = (status) => {
    switch (status) {
      case 'COMPLETED': return '1px solid rgba(16, 185, 129, 0.4)';
      case 'RUNNING': return '1.5px solid var(--primary-cyan)';
      case 'FAILED': return '1px solid rgba(239, 68, 68, 0.4)';
      default: return '1px solid var(--border-color)';
    }
  };

  return (
    <div className="glass-card" style={{ padding: '1.25rem', height: '100%', overflowY: 'auto', display: 'flex', flexDirection: 'column' }}>
      {/* Header & Graph Metrics */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <div>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-main)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Network size={18} color="var(--primary-cyan)" /> Adaptive Dynamic DAG Topology
          </h3>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            {nodes.length} Nodes across {levels.length} Parallel Execution Layers
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', fontSize: '0.75rem' }}>
          <span style={{ background: 'rgba(56, 189, 248, 0.12)', color: 'var(--primary-cyan)', padding: '0.2rem 0.5rem', borderRadius: '6px' }}>
            Running: {runningCount}
          </span>
          <span style={{ background: 'rgba(16, 185, 129, 0.12)', color: 'var(--emerald-success)', padding: '0.2rem 0.5rem', borderRadius: '6px' }}>
            Completed: {completedCount}
          </span>
          <span style={{ background: 'rgba(239, 68, 68, 0.12)', color: 'var(--crimson-danger)', padding: '0.2rem 0.5rem', borderRadius: '6px' }}>
            Failed: {failedCount}
          </span>
          <span style={{ background: 'rgba(255, 255, 255, 0.05)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem', borderRadius: '6px' }}>
            Pending: {pendingCount}
          </span>
        </div>
      </div>

      {/* Visual Topological Level Columns */}
      <div style={{ flex: 1, display: 'flex', gap: '1.25rem', overflowX: 'auto', paddingBottom: '0.5rem' }}>
        {levels.map((level, lIdx) => (
          <div key={lIdx} style={{ flex: 1, minWidth: '220px', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            <div style={{
              fontSize: '0.75rem',
              fontWeight: 700,
              color: 'var(--primary-purple)',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              borderBottom: '1px solid var(--border-color)',
              paddingBottom: '0.4rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.3rem'
            }}>
              <Layers size={13} /> Layer {lIdx + 1}
            </div>

            {level.map((nodeId) => {
              const n = nodes.find((item) => item.id === nodeId) || { id: nodeId, label: nodeId, status: 'PENDING' };
              const isSelected = selectedNode?.id === n.id;
              const deps = n.dependencies || n.depends_on || [];

              return (
                <div
                  key={n.id}
                  onClick={() => setSelectedNode(n)}
                  style={{
                    background: isSelected ? '#f3f4f6' : '#ffffff',
                    border: getBorderColor(n.status),
                    borderRadius: 'var(--radius-sm)',
                    padding: '0.75rem',
                    cursor: 'pointer',
                    transition: 'all 0.15s ease',
                    boxShadow: 'none'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <span style={{ fontSize: '0.75rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color: 'var(--text-main)' }}>
                      {n.id}
                    </span>
                    {getStatusBadge(n.status)}
                  </div>

                  <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-main)', marginBottom: '0.35rem' }}>
                    {n.label || n.description || n.task}
                  </div>

                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span>Agent: <strong style={{ color: 'var(--text-main)' }}>{n.agent_name || n.role || 'Worker'}</strong></span>
                  </div>

                  {deps.length > 0 && (
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '0.35rem', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.25rem' }}>
                      Depends on: <span style={{ color: 'var(--amber-warning)', fontWeight: 600 }}>{deps.join(', ')}</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        ))}
      </div>

      {/* Selected Node Inspector Drawer */}
      {selectedNode && (
        <div
          style={{
            marginTop: '0.85rem',
            padding: '0.85rem',
            background: 'var(--bg-card-subtle)',
            borderRadius: 'var(--radius-sm)',
            border: '1px solid var(--border-color)'
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)' }}>
              Node Detail: {selectedNode.id} – {selectedNode.label}
            </h4>
            <span className={`status-pill ${(selectedNode.status || 'PENDING').toLowerCase()}`}>
              {selectedNode.status || 'PENDING'}
            </span>
          </div>

          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
            Worker Role: <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>{selectedNode.agent_name || selectedNode.role}</span>
          </p>

          <div
            style={{
              background: '#ffffff',
              padding: '0.65rem',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--border-color)',
              fontSize: '0.78rem',
              fontFamily: 'var(--font-mono)',
              whiteSpace: 'pre-wrap',
              color: 'var(--text-main)',
              maxHeight: '150px',
              overflowY: 'auto'
            }}
          >
            {selectedNode.result || selectedNode.output || 'No execution output yet.'}
          </div>
        </div>
      )}
    </div>
  );
}
