import React, { useState, useEffect } from 'react';
import { PlayCircle, StopCircle, CheckCircle, AlertTriangle, Cpu, Users, Clock, Terminal, Network, Wrench, Database, Target, Sliders, ShieldCheck, Zap } from 'lucide-react';
import DAGVisualizer from './DAGVisualizer';
import LiveLogs from './LiveLogs';
import { apiFetch } from '../utils/api';

const COORD_STATES = {
  ROUTING: { label: 'Task Complexity Routing', color: '#111111' },
  TOOL_GEN: { label: 'Dynamic Tool Analysis & Gen', color: '#111111' },
  DECOMPOSING: { label: 'DAG Task Decomposition', color: '#111111' },
  EXECUTING_DAG: { label: 'Executing Worker DAG', color: '#111111' },
  CONVERGING: { label: 'Convergence Detector Audit', color: '#d97706' },
  SYNTHESIZING: { label: 'Final Answer Synthesis', color: '#16a34a' },
  COMPLETED: { label: 'Execution Completed', color: '#16a34a' },
  FAILED: { label: 'Execution Failed', color: '#dc2626' },
  BUDGET_EXCEEDED: { label: 'Budget Limit Exceeded', color: '#dc2626' },
  IDLE: { label: 'Coordinator Idle', color: '#6b7280' }
};

export default function TaskExecution({ taskId, taskData, isExecuting, logs, activeDag, onStopTask, onNavigateNewTask }) {
  const [liveTelemetry, setLiveTelemetry] = useState(null);

  // Poll status endpoint every 1 sec while task is running to guarantee live sync
  useEffect(() => {
    let timer;
    if (isExecuting && taskId) {
      fetchLiveStatus();
      timer = setInterval(fetchLiveStatus, 1000);
    } else if (taskId) {
      fetchLiveStatus();
    }
    return () => clearInterval(timer);
  }, [isExecuting, taskId]);

  const fetchLiveStatus = async () => {
    if (!taskId) return;
    try {
      const res = await apiFetch(`/api/tasks/${taskId}/status`);
      if (res.ok) {
        const data = await res.json();
        setLiveTelemetry(data);
      }
    } catch (err) {
      console.error('Telemetry polling error:', err);
    }
  };

  // Derive values from live telemetry or SSE logs or activeDag
  const status = liveTelemetry?.status || taskData?.status || (isExecuting ? 'RUNNING' : 'COMPLETED');
  const coordState = liveTelemetry?.coordinator_state || 'EXECUTING_DAG';

  const activeWorkers = liveTelemetry?.active_workers || (activeDag?.nodes ? activeDag.nodes.filter(n => n.status === 'RUNNING').map(n => n.agent_name || n.id) : []);
  const completedWorkers = liveTelemetry?.completed_workers || (activeDag?.nodes ? activeDag.nodes.filter(n => n.status === 'COMPLETED').map(n => n.agent_name || n.id) : []);
  const failedWorkers = liveTelemetry?.failed_workers || (activeDag?.nodes ? activeDag.nodes.filter(n => n.status === 'FAILED').map(n => n.agent_name || n.id) : []);
  const totalNodes = activeDag?.nodes ? activeDag.nodes.length : (activeWorkers.length + completedWorkers.length + failedWorkers.length);

  const budget = liveTelemetry?.budget || taskData?.budget || {
    tokens_used: 0, max_tokens: 50000,
    cost_usd: 0.0, max_cost: 1.0,
    steps_executed: 0, steps_completed: 0, max_steps: 10,
    elapsed_time_sec: 0, elapsed_sec: 0, max_time_sec: 180
  };

  const stepsExecuted = budget.steps_executed ?? budget.steps_completed ?? 0;
  const maxSteps = budget.max_steps || 10;
  const elapsedTimeSec = budget.elapsed_time_sec ?? budget.elapsed_sec ?? liveTelemetry?.duration_sec ?? taskData?.duration_sec ?? 0;
  const maxTimeSec = budget.max_time_sec || 180;

  const convergence = liveTelemetry?.convergence || {};
  const toolsUsed = liveTelemetry?.tools_used || ['calculator', 'python_executor', 'search'];
  const finalAnswer = liveTelemetry?.final_answer || taskData?.final_answer;
  const isFinished = !isExecuting && (status === 'COMPLETED' || status === 'FAILED' || status === 'BUDGET_EXCEEDED' || !!finalAnswer);

  // Budget Percentages
  const tokenPct = Math.min(100, Math.round(((budget.tokens_used || 0) / (budget.max_tokens || 50000)) * 100));
  const costPct = Math.min(100, Math.round(((budget.cost_usd || 0) / (budget.max_cost || 1.0)) * 100));
  const stepPct = Math.min(100, Math.round(((stepsExecuted) / (maxSteps)) * 100));
  const timePct = Math.min(100, Math.round(((elapsedTimeSec) / (maxTimeSec)) * 100));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', width: '100%', height: '100%', overflowY: 'auto' }}>
      {/* Top Header Card */}
      <div className="glass-card" style={{ padding: '1.1rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', marginBottom: '0.4rem' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-main)', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>
                {taskId || 'Live Monitoring'}
              </span>
              <span className={`status-pill ${status.toLowerCase()}`}>
                {isExecuting ? 'RUNNING' : status}
              </span>
              <span
                style={{
                  fontSize: '0.72rem',
                  padding: '0.2rem 0.55rem',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-card-subtle)',
                  border: '1px solid var(--border-color)',
                  color: COORD_STATES[coordState]?.color || 'var(--text-main)',
                  fontWeight: 600,
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.35rem'
                }}
              >
                <Zap size={12} /> Coordinator: {COORD_STATES[coordState]?.label || coordState}
              </span>
            </div>
            <h2 style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-main)' }}>
              {liveTelemetry?.question || taskData?.question || 'Live Task Execution'}
            </h2>
          </div>

          <div style={{ display: 'flex', gap: '0.6rem' }}>
            {isExecuting && (
              <button
                style={{
                  background: '#ffffff',
                  border: '1px solid var(--crimson-danger)',
                  color: 'var(--crimson-danger)',
                  padding: '0.45rem 0.9rem',
                  borderRadius: 'var(--radius-sm)',
                  cursor: 'pointer',
                  fontSize: '0.8rem',
                  fontWeight: 600,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.4rem'
                }}
                onClick={() => onStopTask && onStopTask(taskId)}
              >
                <StopCircle size={15} /> Stop Execution
              </button>
            )}

            {!isExecuting && (
              <button className="btn-primary" onClick={onNavigateNewTask}>
                New Task Prompt
              </button>
            )}
          </div>
        </div>

        {/* Live Resource Budget Usage Gauges */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem' }}>
          <BudgetMeter title="Token Usage" current={budget.tokens_used || 0} max={budget.max_tokens || 50000} pct={tokenPct} color="#111111" />
          <BudgetMeter title="Cost ($ USD)" current={`$${(budget.cost_usd || 0).toFixed(4)}`} max={`$${(budget.max_cost || 1.0).toFixed(2)}`} pct={costPct} color="#111111" />
          <BudgetMeter title="Execution Steps" current={stepsExecuted} max={maxSteps} pct={stepPct} color="#111111" />
          <BudgetMeter title="Execution Time" current={`${elapsedTimeSec.toFixed(1)}s`} max={`${Math.round(maxTimeSec)}s`} pct={timePct} color="#111111" />
        </div>
      </div>

      {/* Real-time Workers & Telemetry Strip */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem' }}>
        {/* Workers Status Card */}
        <div className="glass-card" style={{ padding: '1rem' }}>
          <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)', marginBottom: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Users size={16} /> Dynamic Workers Status ({activeWorkers.length} Active / {completedWorkers.length} Done)
          </h4>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.78rem' }}>
            <div>
              <span style={{ color: 'var(--text-muted)' }}>Active Workers: </span>
              {activeWorkers.length === 0 ? (
                <span style={{ color: 'var(--text-dim)' }}>None</span>
              ) : (
                <span style={{ color: 'var(--amber-warning)', fontWeight: 600 }}>{activeWorkers.join(', ')}</span>
              )}
            </div>

            <div>
              <span style={{ color: 'var(--text-muted)' }}>Completed Workers: </span>
              {completedWorkers.length === 0 ? (
                <span style={{ color: 'var(--text-dim)' }}>None</span>
              ) : (
                <span style={{ color: 'var(--emerald-success)', fontWeight: 600 }}>{completedWorkers.join(', ')}</span>
              )}
            </div>

            {failedWorkers.length > 0 && (
              <div>
                <span style={{ color: 'var(--crimson-danger)', fontWeight: 600 }}>Failed Workers: </span>
                <span style={{ color: 'var(--crimson-danger)' }}>{failedWorkers.join(', ')}</span>
              </div>
            )}
          </div>
        </div>

        {/* Tools & Memory Activity Card */}
        <div className="glass-card" style={{ padding: '1rem' }}>
          <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)', marginBottom: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Wrench size={16} /> Active Tool Registry & Memory Stream
          </h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.78rem' }}>
            <div style={{ display: 'flex', gap: '0.3rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <span style={{ color: 'var(--text-muted)' }}>Registered Tools: </span>
              {toolsUsed.map((t, i) => (
                <span key={i} style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', color: 'var(--text-main)', padding: '0.1rem 0.4rem', borderRadius: 'var(--radius-sm)', fontSize: '0.7rem', fontWeight: 500 }}>
                  {typeof t === 'string' ? t : t.name}
                </span>
              ))}
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)' }}>Memory Logs Stream: </span>
              <span style={{ color: 'var(--text-main)', fontWeight: 600 }}>{logs.length} events logged in SQLite/Redis</span>
            </div>
          </div>
        </div>

        {/* Convergence State Card */}
        <div className="glass-card" style={{ padding: '1rem' }}>
          <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--amber-warning)', marginBottom: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Target size={16} /> Convergence Detector Telemetry
          </h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem', fontSize: '0.78rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-muted)' }}>Status:</span>
              <strong style={{ color: 'var(--amber-warning)' }}>{convergence.status || 'CONTINUE'}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-muted)' }}>Round Number:</span>
              <strong style={{ color: 'var(--text-main)' }}>{convergence.round_number || 1}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-muted)' }}>Quality Score:</span>
              <strong style={{ color: 'var(--emerald-success)' }}>{convergence.quality_score !== undefined ? convergence.quality_score : '0.8500'}</strong>
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
              Reason: {convergence.reason || 'Evaluating output quality across parallel levels...'}
            </div>
          </div>
        </div>
      </div>

      {/* Completion Final Answer & Execution Summary Card */}
      {isFinished && (
        <div className="glass-card" style={{ padding: '1.25rem', border: status === 'FAILED' || status === 'BUDGET_EXCEEDED' ? '1px solid var(--crimson-danger)' : '1px solid var(--border-color)' }}>
          {status === 'FAILED' || status === 'BUDGET_EXCEEDED' ? (
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--crimson-danger)', display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.85rem' }}>
              <AlertTriangle size={18} /> {status === 'BUDGET_EXCEEDED' ? 'BUDGET LIMIT EXCEEDED' : 'EXECUTION FAILED'}
            </h3>
          ) : (
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--emerald-success)', display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.85rem' }}>
              <CheckCircle size={18} /> FINAL ANSWER
            </h3>
          )}

          <div style={{ background: '#ffffff', padding: '1.1rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', fontSize: '0.9rem', color: status === 'FAILED' ? 'var(--crimson-danger)' : 'var(--text-main)', whiteSpace: 'pre-wrap', lineHeight: 1.6, marginBottom: '1.1rem' }}>
            {finalAnswer || (status === 'FAILED' ? 'Task execution failed. See logs below for error details.' : 'Task completed.')}
          </div>

          <h4 style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)', marginBottom: '0.65rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <ShieldCheck size={15} /> Task Execution Summary
          </h4>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.75rem', background: 'var(--bg-card-subtle)', padding: '0.85rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', fontSize: '0.8rem' }}>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Total Workers</span>
              <strong style={{ color: 'var(--text-main)', fontSize: '0.95rem' }}>{totalNodes || completedWorkers.length || 1}</strong>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Total Rounds</span>
              <strong style={{ color: 'var(--text-main)', fontSize: '0.95rem' }}>{convergence.round_number || 1}</strong>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Tools Used</span>
              <strong style={{ color: 'var(--text-main)', fontSize: '0.88rem' }}>{toolsUsed.length} Active Tools</strong>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Execution Steps</span>
              <strong style={{ color: 'var(--text-main)', fontSize: '0.95rem' }}>{stepsExecuted} / {maxSteps}</strong>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Execution Time</span>
              <strong style={{ color: 'var(--amber-warning)', fontSize: '0.95rem' }}>{elapsedTimeSec.toFixed(2)}s / {Math.round(maxTimeSec)}s</strong>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Token Usage</span>
              <strong style={{ color: 'var(--emerald-success)', fontSize: '0.95rem' }}>{budget.tokens_used || liveTelemetry?.total_tokens || 0}</strong>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Convergence Reason</span>
              <span style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>{convergence.reason || 'Reached task completion'}</span>
            </div>
            <div>
              <span style={{ color: 'var(--text-muted)', display: 'block' }}>Budget Status</span>
              <strong style={{ color: status === 'BUDGET_EXCEEDED' ? 'var(--crimson-danger)' : 'var(--emerald-success)', fontSize: '0.85rem' }}>
                {status === 'BUDGET_EXCEEDED' ? 'EXCEEDED' : 'WITHIN LIMITS'} (${(budget.cost_usd || 0).toFixed(4)})
              </strong>
            </div>
          </div>
        </div>
      )}

      {/* Main Split: Live DAG Graph & Real-Time Event Logs */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', minHeight: '420px' }}>
        <div style={{ height: '100%' }}>
          <DAGVisualizer dag={activeDag || liveTelemetry?.dag} />
        </div>

        <div style={{ height: '100%' }}>
          <LiveLogs logs={logs} />
        </div>
      </div>
    </div>
  );
}

function BudgetMeter({ title, current, max, pct, color }) {
  return (
    <div style={{ background: '#ffffff', padding: '0.6rem 0.75rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', marginBottom: '0.3rem' }}>
        <span style={{ color: 'var(--text-muted)' }}>{title}</span>
        <span style={{ color: 'var(--text-main)', fontWeight: 600, fontFamily: 'var(--font-mono)' }}>{current} / {max}</span>
      </div>
      <div style={{ width: '100%', height: '5px', background: '#f3f4f6', borderRadius: '2px', overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, transition: 'width 0.3s ease' }} />
      </div>
    </div>
  );
}
