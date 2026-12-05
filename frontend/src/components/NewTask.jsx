import React, { useState } from 'react';
import { Play, Sparkles, Sliders, Shield } from 'lucide-react';

const EXAMPLE_TASKS = [
  "Calculate 25 * 48.",
  "Analyze this text: The system load spikes during peak concurrency due to transaction locks and unindexed database queries.",
  "Summarize this paragraph: Dynamic multi-agent systems coordinate autonomous specialized workers to decompose complex tasks into adaptive dependency graphs, executing parallel nodes while ensuring real-time convergence.",
  "Create a task execution plan for building a scalable microservice architecture.",
  "Demonstrate a multi-agent workflow comparing PostgreSQL vs MongoDB for enterprise SaaS."
];

export default function NewTask({ onExecute, isExecuting }) {
  const [question, setQuestion] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [budget, setBudget] = useState({
    max_tokens: 50000,
    max_cost: 1.00,
    max_steps: 10,
    max_time_sec: 180.0
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!question.trim() || isExecuting) return;
    onExecute(question, budget);
  };

  const handleSelectExample = (ex) => {
    setQuestion(ex);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', width: '100%', maxWidth: '900px', margin: '0 auto', overflowY: 'auto' }}>
      <div className="glass-card" style={{ padding: '1.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
          <div>
            <h2 style={{ fontSize: '1.2rem', fontWeight: 600, color: 'var(--text-main)' }}>Submit New Problem Task</h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
              MULTI-AGENT will dynamically analyze, decompose, create worker agents, and synthesize results.
            </p>
          </div>
          <button
            type="button"
            style={{
              background: 'transparent',
              border: '1px solid var(--border-color)',
              color: showAdvanced ? 'var(--primary-cyan)' : 'var(--text-muted)',
              padding: '0.4rem 0.8rem',
              borderRadius: '8px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.4rem',
              fontSize: '0.8rem'
            }}
            onClick={() => setShowAdvanced(!showAdvanced)}
          >
            <Sliders size={14} /> Budget Config
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <textarea
            rows={5}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Describe your complex task or problem prompt here in detail..."
            style={{
              width: '100%',
              background: '#ffffff',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              padding: '0.85rem',
              color: 'var(--text-main)',
              fontFamily: 'var(--font-sans)',
              fontSize: '0.9rem',
              resize: 'vertical',
              outline: 'none'
            }}
          />

          {showAdvanced && (
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                gap: '0.85rem',
                background: 'var(--bg-card-subtle)',
                padding: '0.85rem',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border-color)'
              }}
            >
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Max Tokens</label>
                <input
                  type="number"
                  value={budget.max_tokens}
                  onChange={(e) => setBudget({ ...budget, max_tokens: parseInt(e.target.value) || 1000 })}
                  style={{ width: '100%', background: '#ffffff', border: '1px solid var(--border-color)', color: 'var(--text-main)', padding: '0.35rem 0.5rem', borderRadius: 'var(--radius-sm)', marginTop: '0.2rem' }}
                />
              </div>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Max Cost ($ USD)</label>
                <input
                  type="number"
                  step="0.05"
                  value={budget.max_cost}
                  onChange={(e) => setBudget({ ...budget, max_cost: parseFloat(e.target.value) || 0.1 })}
                  style={{ width: '100%', background: '#ffffff', border: '1px solid var(--border-color)', color: 'var(--text-main)', padding: '0.35rem 0.5rem', borderRadius: 'var(--radius-sm)', marginTop: '0.2rem' }}
                />
              </div>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Max Execution Steps</label>
                <input
                  type="number"
                  value={budget.max_steps}
                  onChange={(e) => setBudget({ ...budget, max_steps: parseInt(e.target.value) || 1 })}
                  style={{ width: '100%', background: '#ffffff', border: '1px solid var(--border-color)', color: 'var(--text-main)', padding: '0.35rem 0.5rem', borderRadius: 'var(--radius-sm)', marginTop: '0.2rem' }}
                />
              </div>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Max Time (Sec)</label>
                <input
                  type="number"
                  value={budget.max_time_sec}
                  onChange={(e) => setBudget({ ...budget, max_time_sec: parseFloat(e.target.value) || 10 })}
                  style={{ width: '100%', background: '#ffffff', border: '1px solid var(--border-color)', color: 'var(--text-main)', padding: '0.35rem 0.5rem', borderRadius: 'var(--radius-sm)', marginTop: '0.2rem' }}
                />
              </div>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              <Shield size={14} color="var(--text-main)" />
              Protected by AST code validator & budget manager
            </div>
            <button type="submit" className="btn-primary" disabled={isExecuting || !question.trim()}>
              <Play size={15} /> {isExecuting ? 'Executing System...' : 'Execute Task'}
            </button>
          </div>
        </form>
      </div>

      {/* Preset Example Prompts */}
      <div className="glass-card" style={{ padding: '1.1rem' }}>
        <h3 style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--text-main)', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
          <Sparkles size={15} color="var(--amber-warning)" /> Recommended Preset Example Tasks
        </h3>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {EXAMPLE_TASKS.map((ex, idx) => (
            <div
              key={idx}
              onClick={() => handleSelectExample(ex)}
              style={{
                padding: '0.65rem 0.85rem',
                background: '#ffffff',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.83rem',
                color: 'var(--text-main)',
                cursor: 'pointer',
                transition: 'all 0.15s ease'
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.background = 'var(--bg-card-hover)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.background = '#ffffff';
              }}
            >
              {ex}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
