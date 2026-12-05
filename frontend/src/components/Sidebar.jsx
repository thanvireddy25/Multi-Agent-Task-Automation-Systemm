import React from 'react';
import {
  LayoutDashboard,
  PlusCircle,
  PlayCircle,
  Users,
  Network,
  History,
  Settings,
  LogOut,
  X
} from 'lucide-react';

export default function Sidebar({ activeTab, setActiveTab, isOpen, setIsOpen, user, onLogout }) {
  const tabs = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'new_task', label: 'New Task', icon: PlusCircle },
    { id: 'execution', label: 'Task Execution', icon: PlayCircle },
    { id: 'agents', label: 'Agents', icon: Users },
    { id: 'dag', label: 'DAG Visualization', icon: Network },
    { id: 'history', label: 'Task History', icon: History },
    { id: 'profile', label: 'Profile & Memory', icon: Settings },
  ];

  const handleTabClick = (tabId) => {
    setActiveTab(tabId);
    if (window.innerWidth < 1024 && setIsOpen) {
      setIsOpen(false);
    }
  };

  return (
    <>
      {/* Mobile Backdrop Overlay */}
      {isOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setIsOpen(false)}
        />
      )}

      <aside className={`app-sidebar ${isOpen ? 'open' : ''}`}>
        {/* Branding Section at Top of Sidebar */}
        <div className="sidebar-brand">
          <div className="brand-section">
            <div className="brand-icon">⚡</div>
            <div className="brand-text">
              <span className="brand-title">MULTI-AGENT</span>
              <span className="brand-badge">Enterprise Control</span>
            </div>
          </div>
          {setIsOpen && (
            <button className="mobile-close-btn" onClick={() => setIsOpen(false)}>
              <X size={18} />
            </button>
          )}
        </div>

        {/* Vertical Navigation Items */}
        <nav className="sidebar-nav">
          <div className="nav-section-label">WORKSPACE</div>
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                className={`sidebar-nav-item ${isActive ? 'active' : ''}`}
                onClick={() => handleTabClick(tab.id)}
              >
                <Icon size={18} className="nav-icon" />
                <span className="nav-label">{tab.label}</span>
                {isActive && <div className="active-indicator" />}
              </button>
            );
          })}
        </nav>

        {/* Sidebar Footer with User & Logout */}
        <div className="sidebar-footer" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
          {user && (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--ink)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {user.full_name}
                </div>
                <div style={{ fontSize: '0.68rem', color: 'var(--muted-text)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {user.email}
                </div>
              </div>
              <button
                type="button"
                onClick={onLogout}
                title="Log out"
                className="btn-secondary"
                style={{ padding: '0.3rem 0.55rem', fontSize: '0.72rem' }}
              >
                <LogOut size={13} />
              </button>
            </div>
          )}
          <div className="system-version">
            <span>MULTI-AGENT Core v1.0</span>
            <span className="status-tag">ACTIVE</span>
          </div>
        </div>
      </aside>
    </>
  );
}
