import React, { useEffect, useRef, useState } from 'react';
import { Terminal, Search, Filter, ChevronDown, ChevronRight, Shield, Wrench, Cpu, CheckCircle } from 'lucide-react';

export default function LiveLogs({ logs = [] }) {
  const endRef = useRef(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [expandedLogIdx, setExpandedLogIdx] = useState(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  const getEventBadge = (type = 'INFO') => {
    const t = type.toUpperCase();
    if (t.includes('START') || t.includes('CONNECTED')) {
      return <span style={{ background: '#f3f4f6', color: '#111111', border: '1px solid #e5e7eb', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>START</span>;
    } else if (t.includes('COMPLETE') || t.includes('SUCCESS') || t.includes('FINAL_ANSWER')) {
      return <span style={{ background: 'rgba(22, 163, 74, 0.12)', color: '#16a34a', border: '1px solid rgba(22, 163, 74, 0.25)', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>SUCCESS</span>;
    } else if (t.includes('WORKER')) {
      return <span style={{ background: '#f3f4f6', color: '#111111', border: '1px solid #e5e7eb', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>WORKER</span>;
    } else if (t.includes('TOOL')) {
      return <span style={{ background: '#f3f4f6', color: '#111111', border: '1px solid #e5e7eb', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>TOOL</span>;
    } else if (t.includes('MEMORY')) {
      return <span style={{ background: '#f3f4f6', color: '#111111', border: '1px solid #e5e7eb', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>MEMORY</span>;
    } else if (t.includes('BUDGET')) {
      return <span style={{ background: 'rgba(217, 119, 6, 0.12)', color: '#d97706', border: '1px solid rgba(217, 119, 6, 0.25)', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>BUDGET</span>;
    } else if (t.includes('CONVERG')) {
      return <span style={{ background: 'rgba(217, 119, 6, 0.12)', color: '#d97706', border: '1px solid rgba(217, 119, 6, 0.25)', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>CONVERGE</span>;
    } else if (t.includes('ERROR') || t.includes('FAIL') || t.includes('EXCEEDED')) {
      return <span style={{ background: 'rgba(220, 38, 38, 0.12)', color: '#dc2626', border: '1px solid rgba(220, 38, 38, 0.25)', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>ERROR</span>;
    }
    return <span style={{ background: '#f3f4f6', color: '#6b7280', border: '1px solid #e5e7eb', padding: '0.1rem 0.4rem', borderRadius: '4px', fontSize: '0.68rem', fontWeight: 600 }}>{type}</span>;
  };

  const filteredLogs = logs.filter((log) => {
    const text = (log.text || log.message || '').toLowerCase();
    const who = (log.who || log.agent_name || log.worker_id || '').toLowerCase();
    const evt = (log.event_type || log.event || '').toLowerCase();

    const matchesSearch =
      text.includes(searchTerm.toLowerCase()) ||
      who.includes(searchTerm.toLowerCase()) ||
      evt.includes(searchTerm.toLowerCase());

    if (!matchesSearch) return false;

    if (categoryFilter === 'ALL') return true;
    if (categoryFilter === 'WORKER') return evt.includes('worker') || evt.includes('node');
    if (categoryFilter === 'TOOL') return evt.includes('tool');
    if (categoryFilter === 'MEMORY') return evt.includes('memory');
    if (categoryFilter === 'BUDGET') return evt.includes('budget');
    if (categoryFilter === 'CONVERGENCE') return evt.includes('converg');
    if (categoryFilter === 'ERROR') return evt.includes('error') || evt.includes('fail') || evt.includes('exceeded');
    return true;
  });

  return (
    <div className="glass-card" style={{ padding: '1rem', height: '100%', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      {/* Header & Filter Toolbar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <Terminal size={16} color="var(--text-main)" />
          <h3 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)' }}>
            Real-Time Observability Logs ({filteredLogs.length})
          </h3>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <div style={{ position: 'relative' }}>
            <Search size={12} style={{ position: 'absolute', left: '8px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              type="text"
              placeholder="Search logs..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{
                background: '#ffffff',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                padding: '0.25rem 0.5rem 0.25rem 1.6rem',
                color: 'var(--text-main)',
                fontSize: '0.75rem',
                outline: 'none',
                width: '140px'
              }}
            />
          </div>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            style={{
              background: '#ffffff',
              border: '1px solid var(--border-color)',
              color: 'var(--text-main)',
              padding: '0.25rem 0.5rem',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.75rem',
              outline: 'none'
            }}
          >
            <option value="ALL">All Events</option>
            <option value="WORKER">Worker Events</option>
            <option value="TOOL">Tool Executions</option>
            <option value="MEMORY">Memory Activity</option>
            <option value="BUDGET">Budget Checks</option>
            <option value="CONVERGENCE">Convergence Audits</option>
            <option value="ERROR">Errors & Failures</option>
          </select>
        </div>
      </div>

      {/* Log Console Output Container */}
      <div
        style={{
          flex: 1,
          background: '#f8f9fa',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-sm)',
          padding: '0.75rem',
          fontFamily: 'var(--font-mono)',
          fontSize: '0.76rem',
          overflowY: 'auto',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.45rem'
        }}
      >
        {filteredLogs.length === 0 ? (
          <div style={{ color: 'var(--text-muted)', textAlign: 'center', marginTop: '2rem' }}>
            Waiting for event stream...
          </div>
        ) : (
          filteredLogs.map((log, idx) => {
            const isExpanded = expandedLogIdx === idx;
            const details = log.details || log.metadata || {};
            const hasDetails = Object.keys(details).length > 0;

            return (
              <div key={idx} style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem', borderBottom: '1px solid var(--border-subtle)', paddingBottom: '0.35rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                  {hasDetails && (
                    <button
                      onClick={() => setExpandedLogIdx(isExpanded ? null : idx)}
                      style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', padding: 0, display: 'flex' }}
                    >
                      {isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                    </button>
                  )}
                  {getEventBadge(log.event_type || log.event)}
                  <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>[{log.who || log.agent_name || log.worker_id || 'System'}]</span>
                  <span style={{ color: 'var(--text-main)' }}>{log.text || log.message}</span>
                </div>

                {log.code && (
                  <pre style={{ background: '#ffffff', border: '1px solid var(--border-color)', padding: '0.4rem', borderRadius: 'var(--radius-sm)', color: 'var(--text-main)', overflowX: 'auto', fontSize: '0.7rem' }}>
                    {log.code}
                  </pre>
                )}

                {isExpanded && hasDetails && (
                  <div style={{ background: '#ffffff', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.5rem', marginTop: '0.3rem' }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-main)', fontWeight: 600, marginBottom: '0.25rem' }}>Structured Event Metadata:</div>
                    <pre style={{ color: 'var(--text-muted)', fontSize: '0.7rem', overflowX: 'auto' }}>
                      {JSON.stringify(details, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            );
          })
        )}
        <div ref={endRef} />
      </div>
    </div>
  );
}
