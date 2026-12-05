import React, { useState } from 'react';
import { Play, Sparkles, Sliders, ShieldCheck, CheckCircle, AlertTriangle } from 'lucide-react';

const PRESETS = [
  "Analyze AAPL quarterly revenue growth and calculate percentage change",
  "Research quantum computing basics and summarize key breakthroughs",
  "Calculate compound interest for $10,000 at 5% over 10 years",
  "What is the weather in Tokyo and calculate temperature in Fahrenheit?"
];

export default function ExecutionPanel({ onExecute, isExecuting, lastResult }) {
  const [question, setQuestion] = useState('');
  const [showBudget, setShowBudget] = useState(false);
  const [budget, setBudget] = useState({
    max_tokens: 50000,
    max_cost: 1.0,
    max_steps: 10,
    max_time_sec: 180
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!question.trim() || isExecuting) return;
    onExecute(question, budget);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', height: '100%' }}>
      {/* Input Box Card */}
      <div className="glass-card" style={{ padding: '1.2rem' }}>
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <label style={{ fontSize: '0.9rem', fontWeight: 600, color: '#111111', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Sparkles size={16} color="#6B7280" /> Task Description
            </label>

            <button
              type="button"
              onClick={() => setShowBudget(!showBudget)}
              style={{
                background: 'transparent',
                border: 'none',
                color: 'var(--text-muted)',
                cursor: 'pointer',
                fontSize: '0.8rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.3rem'
              }}
            >
              <Sliders size={14} /> Budget Config {showBudget ? '▲' : '▼'}
            </button>
          </div>

          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask MULTI-AGENT anything... e.g. Analyze stock data, research topics, or perform complex multi-step tasks"
            rows={3}
            style={{
              width: '100%',
              background: '#FFFFFF',
              border: '1px solid var(--border-color)',
              borderRadius: '6px',
              padding: '0.75rem',
              color: 'var(--text-main)',
              fontFamily: 'var(--font-sans)',
              fontSize: '0.95rem',
              resize: 'vertical',
              outline: 'none'
            }}
          />

          {showBudget && (
            <div style={{
              background: '#F8F9FA',
              padding: '0.8rem',
              borderRadius: '6px',
              border: '1px solid var(--border-color)',
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: '0.8rem',
              fontSize: '0.8rem'
            }}>
              <div>
                <label style={{ display: 'block', color: 'var(--text-muted)' }}>Max Tokens: {budget.max_tokens}</label>
                <input
                  type="range"
                  min="5000"
                  max="100000"
                  step="5000"
                  value={budget.max_tokens}
                  onChange={(e) => setBudget({ ...budget, max_tokens: parseInt(e.target.value) })}
                  style={{ width: '100%' }}
                />
              </div>

              <div>
                <label style={{ display: 'block', color: 'var(--text-muted)' }}>Max Cost ($): ${budget.max_cost.toFixed(2)}</label>
                <input
                  type="range"
                  min="0.1"
                  max="5.0"
                  step="0.1"
                  value={budget.max_cost}
                  onChange={(e) => setBudget({ ...budget, max_cost: parseFloat(e.target.value) })}
                  style={{ width: '100%' }}
                />
              </div>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              {PRESETS.map((p, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => setQuestion(p)}
                  style={{
                    background: '#F3F4F6',
                    border: '1px solid #E5E7EB',
                    color: '#374151',
                    borderRadius: '15px',
                    padding: '0.2rem 0.6rem',
                    fontSize: '0.75rem',
                    cursor: 'pointer'
                  }}
                >
                  Preset {i+1}
                </button>
              ))}
            </div>

            <button type="submit" className="btn-primary" disabled={isExecuting || !question.trim()}>
              <Play size={16} />
              {isExecuting ? 'Executing...' : 'Execute Task'}
            </button>
          </div>
        </form>
      </div>

      {/* Synthesis Output Card */}
      {lastResult && (
        <div className="glass-card" style={{ flex: 1, padding: '1.2rem', overflowY: 'auto' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
            <h3 style={{ fontSize: '1rem', color: '#111111', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <CheckCircle size={18} color="var(--emerald-success)" />
              Final Answer Synthesis
            </h3>

            {lastResult.budget && (
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Tokens: {lastResult.budget.tokens_used} | Cost: ${lastResult.budget.cost_usd}
              </span>
            )}
          </div>

          <div style={{
            background: '#F8F9FA',
            padding: '1rem',
            borderRadius: '6px',
            border: '1px solid var(--border-color)',
            fontSize: '0.95rem',
            whiteSpace: 'pre-wrap',
            color: '#111111'
          }}>
            {lastResult.final_answer}
          </div>
        </div>
      )}
    </div>
  );
}

