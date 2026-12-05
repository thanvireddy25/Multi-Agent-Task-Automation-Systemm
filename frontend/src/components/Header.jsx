import React from 'react';
import { Menu, User, LogOut } from 'lucide-react';

export default function Header({ activeTab, health, onToggleSidebar, user, onOpenProfile, onLogout }) {
  const isOnline = health?.status === 'healthy';
  const redisOk = health?.redis_connected;

  const pageTitles = {
    dashboard: 'Dashboard Overview',
    new_task: 'Submit New Task',
    execution: 'Task Execution Monitor',
    agents: 'Dynamic Agent Monitor',
    dag: 'Adaptive DAG Visualization',
    history: 'Task History & Traces',
    task_details: 'Task Detailed Analysis',
    profile: 'Profile & Settings',
  };

  return (
    <header className="main-header">
      <div className="header-left">
        <button className="mobile-menu-btn" onClick={onToggleSidebar} aria-label="Toggle Sidebar">
          <Menu size={20} />
        </button>
        <h2 className="page-title">{pageTitles[activeTab] || 'Dashboard'}</h2>
      </div>

      <div className="system-status">
        <div className="status-item">
          <div className={`dot ${isOnline ? 'online' : 'offline'}`}></div>
          <span>API: {isOnline ? 'Active' : 'Offline'}</span>
        </div>
        <div className="status-item">
          <div className={`dot ${redisOk ? 'online' : 'warning'}`}></div>
          <span>Redis: {redisOk ? 'Live' : 'Fallback'}</span>
        </div>
        <div className="status-item">
          <div className="dot online"></div>
          <span>SQLite: WAL</span>
        </div>
        {user && (
          <>
            <button
              type="button"
              className="status-item"
              onClick={onOpenProfile}
              style={{ cursor: 'pointer', background: 'var(--canvas)' }}
              title="Open Profile & Settings"
            >
              <User size={13} />
              <span>{user.full_name}</span>
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={onLogout}
              style={{ padding: '0.28rem 0.7rem', fontSize: '0.76rem' }}
            >
              <LogOut size={13} /> Logout
            </button>
          </>
        )}
      </div>
    </header>
  );
}
