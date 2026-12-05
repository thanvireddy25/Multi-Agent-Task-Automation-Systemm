import React, { useEffect, useState } from 'react';
import { Database, Zap, FileText } from 'lucide-react';
import { apiFetch } from '../utils/api';

export default function MemoryInspector() {
  const [tools, setTools] = useState([]);

  useEffect(() => {
    apiFetch('/api/tools')
      .then((res) => res.json())
      .then((data) => setTools(data.registered_tools || []))
      .catch(() => {});
  }, []);

  return (
    <div className="glass-card" style={{ padding: '1.2rem', height: '100%', overflowY: 'auto' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
        <Database size={18} color="#111111" />
        <h3 style={{ fontSize: '1rem', color: '#111111' }}>Hierarchical Memory Inspector</h3>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
        {/* Layer 1: Redis Short/Mid-Term */}
        <div style={{ background: '#F8F9FA', border: '1px solid var(--border-color)', borderRadius: '6px', padding: '1rem' }}>
          <h4 style={{ color: '#111111', fontSize: '0.9rem', marginBottom: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Zap size={16} color="#6B7280" /> Short/Mid-Term Memory (Redis)
          </h4>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            Stores session context snapshots, working notes, active logs, and real-time SSE stream events.
          </p>
        </div>

        {/* Layer 2: SQLite Long-Term */}
        <div style={{ background: '#F8F9FA', border: '1px solid var(--border-color)', borderRadius: '6px', padding: '1rem' }}>
          <h4 style={{ color: '#111111', fontSize: '0.9rem', marginBottom: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <FileText size={16} color="#6B7280" /> Long-Term Memory (SQLite)
          </h4>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            Stores permanent task records, subtask DAG topologies, agent trace history, and dynamically generated Python tools.
          </p>
        </div>
      </div>

      <h4 style={{ marginTop: '1.5rem', marginBottom: '0.8rem', fontSize: '0.9rem', color: '#111111' }}>
        Dynamic Tool Registry ({tools.length} Tools Stored in SQLite)
      </h4>

      {tools.length === 0 ? (
        <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
          No dynamic tools registered yet. Base tools (calculator, search) are built-in.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          {tools.map((t, idx) => (
            <div key={idx} style={{ background: '#F8F9FA', border: '1px solid var(--border-color)', padding: '0.8rem', borderRadius: '6px' }}>
              <div style={{ fontWeight: 600, color: '#111111', fontSize: '0.85rem' }}>{t.name}</div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>{t.description}</div>
              {t.code && (
                <pre style={{ background: '#FFFFFF', border: '1px solid #E5E7EB', padding: '0.4rem', borderRadius: '4px', fontSize: '0.72rem', fontFamily: 'var(--font-mono)', color: '#111111' }}>
                  {t.code}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

