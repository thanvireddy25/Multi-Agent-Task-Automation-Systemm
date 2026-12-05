import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import Dashboard from './components/Dashboard';
import NewTask from './components/NewTask';
import TaskExecution from './components/TaskExecution';
import AgentMonitor from './components/AgentMonitor';
import DAGVisualizer from './components/DAGVisualizer';
import TaskHistory from './components/TaskHistory';
import TaskDetails from './components/TaskDetails';
import ProfileSettings from './components/ProfileSettings';
import LoginPage from './components/LoginPage';
import SignupPage from './components/SignupPage';
import { useAuth } from './context/AuthContext';
import { apiFetch, getStoredToken } from './utils/api';

const TAB_PATHS = {
  dashboard: '/',
  new_task: '/new-task',
  execution: '/execution',
  agents: '/agents',
  dag: '/dag',
  history: '/history',
  task_details: '/task-details',
  profile: '/profile',
};

function pathToTab(pathname) {
  for (const [tab, p] of Object.entries(TAB_PATHS)) {
    if (p === pathname) return tab;
  }
  return 'dashboard';
}

export default function App() {
  const { user, isAuthenticated, loading, logout } = useAuth();
  const [authView, setAuthView] = useState(() =>
    window.location.pathname === '/signup' ? 'signup' : 'login'
  );
  const [prefilledEmail, setPrefilledEmail] = useState('');
  const [loginInfoMessage, setLoginInfoMessage] = useState('');
  const [activeTab, setActiveTab] = useState(() => pathToTab(window.location.pathname));
  const [health, setHealth] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  // Execution & Live Stream State (reset when user changes/logs out)
  const [currentTaskId, setCurrentTaskId] = useState(null);
  const [currentTaskData, setCurrentTaskData] = useState(null);
  const [isExecuting, setIsExecuting] = useState(false);
  const [logs, setLogs] = useState([]);
  const [activeDag, setActiveDag] = useState(null);

  // Selected Task for Details View
  const [selectedTaskId, setSelectedTaskId] = useState(null);

  // Sync URL with browser history
  useEffect(() => {
    const onPopState = () => {
      const p = window.location.pathname;
      if (!isAuthenticated) {
        setAuthView(p === '/signup' ? 'signup' : 'login');
      } else {
        setActiveTab(pathToTab(p));
      }
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, [isAuthenticated]);

  // Enforce protected vs auth route redirects
  useEffect(() => {
    if (loading) return;
    const p = window.location.pathname;
    if (!isAuthenticated) {
      if (p !== '/login' && p !== '/signup') {
        window.history.replaceState(null, '', '/login');
        setAuthView('login');
      }
      // Clear any previous user's in-memory execution state
      setCurrentTaskId(null);
      setCurrentTaskData(null);
      setIsExecuting(false);
      setLogs([]);
      setActiveDag(null);
      setSelectedTaskId(null);
    } else if (p === '/login' || p === '/signup') {
      window.history.replaceState(null, '', '/');
      setActiveTab('dashboard');
    }
  }, [isAuthenticated, loading]);

  const navigateTab = (tabId) => {
    setActiveTab(tabId);
    const targetPath = TAB_PATHS[tabId] || '/';
    if (window.location.pathname !== targetPath) {
      window.history.pushState(null, '', targetPath);
    }
  };

  const navigateAuth = (view, emailToPrefill = '', infoMsg = '') => {
    setAuthView(view);
    if (emailToPrefill) {
      setPrefilledEmail(emailToPrefill);
    } else if (view === 'signup') {
      setPrefilledEmail('');
    }
    setLoginInfoMessage(infoMsg);
    const targetPath = view === 'signup' ? '/signup' : '/login';
    if (window.location.pathname !== targetPath) {
      window.history.pushState(null, '', targetPath);
    }
  };

  // System Health Check on mount & interval
  useEffect(() => {
    checkHealth();
    const interval = setInterval(checkHealth, 5000);
    return () => clearInterval(interval);
  }, []);

  const checkHealth = () => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((data) => setHealth(data))
      .catch(() => setHealth({ status: 'offline' }));
  };

  // Handle new task submission
  const handleExecuteTask = async (question, budgetOptions) => {
    setIsExecuting(true);
    setLogs([]);
    setCurrentTaskData({ question, status: 'RUNNING' });
    setActiveDag(null);

    const tempTaskId = `task_${Math.random().toString(36).substring(2, 10)}`;
    setCurrentTaskId(tempTaskId);

    // Switch tab to Task Execution view immediately
    navigateTab('execution');

    // Subscribe to real-time SSE log stream (authenticated via cookie + optional query token)
    const token = getStoredToken();
    const streamUrl = token
      ? `/api/stream/${tempTaskId}?token=${encodeURIComponent(token)}`
      : `/api/stream/${tempTaskId}`;
    const eventSource = new EventSource(streamUrl);
    eventSource.onmessage = (event) => {
      try {
        const logData = JSON.parse(event.data);
        setLogs((prev) => [...prev, logData]);

        if (logData.event_type === 'DAG_READY' && logData.details) {
          setActiveDag(logData.details);
        }
      } catch (e) {
        console.error('Failed to parse SSE event:', e);
      }
    };

    try {
      const response = await apiFetch('/api/tasks', {
        method: 'POST',
        body: JSON.stringify({
          question,
          budget: budgetOptions,
          task_id: tempTaskId
        })
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'Task execution failed');
      }
      setCurrentTaskData(data);
      if (data.task_id) setCurrentTaskId(data.task_id);
      if (data.dag) setActiveDag(data.dag);
    } catch (err) {
      console.error('Task execution error:', err);
      setLogs((prev) => [...prev, { event_type: 'TASK_ERROR', who: 'System', text: err.message }]);
      setCurrentTaskData((prev) => ({ ...prev, status: 'FAILED' }));
    } finally {
      setIsExecuting(false);
      eventSource.close();
    }
  };

  // Stop running task
  const handleStopTask = async (taskIdToStop) => {
    if (!taskIdToStop) return;
    try {
      await apiFetch(`/api/tasks/${taskIdToStop}/stop`, { method: 'POST' });
      setCurrentTaskData((prev) => ({ ...prev, status: 'STOPPED' }));
      setIsExecuting(false);
    } catch (err) {
      console.error('Failed to stop task:', err);
    }
  };

  // Select a task to view in TaskDetails page
  const handleSelectTaskDetails = (taskOrId) => {
    const id = typeof taskOrId === 'string' ? taskOrId : taskOrId.id;
    setSelectedTaskId(id);
    navigateTab('task_details');
  };

  const handleLogout = async () => {
    await logout();
    navigateAuth('login');
  };

  if (loading) {
    return (
      <div className="auth-shell">
        <div className="glass-card" style={{ padding: '2rem 2.5rem', textAlign: 'center' }}>
          <div style={{ fontWeight: 600, fontSize: '0.95rem', color: 'var(--ink)' }}>
            Verifying your DynaAgent session...
          </div>
        </div>
      </div>
    );
  }

  // Unauthenticated gate: render only Login or Sign Up
  if (!isAuthenticated) {
    if (authView === 'signup') {
      return (
        <SignupPage
          onNavigateLogin={(email) => navigateAuth('login', email || '', '')}
          onRegistered={(registeredEmail) =>
            navigateAuth(
              'login',
              registeredEmail,
              'Account created successfully! Please log in to continue.'
            )
          }
        />
      );
    }
    return (
      <LoginPage
        initialEmail={prefilledEmail}
        infoMessage={loginInfoMessage}
        onNavigateSignup={() => navigateAuth('signup')}
        onSuccess={() => {
          setPrefilledEmail('');
          setLoginInfoMessage('');
          navigateTab('dashboard');
        }}
      />
    );
  }

  return (
    <div className="app-container">
      {/* Fixed Left Vertical Sidebar */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={navigateTab}
        isOpen={isSidebarOpen}
        setIsOpen={setIsSidebarOpen}
        user={user}
        onLogout={handleLogout}
      />

      {/* Main Right Content Area */}
      <div className="app-main-wrapper">
        <Header
          activeTab={activeTab}
          health={health}
          onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
          user={user}
          onOpenProfile={() => navigateTab('profile')}
          onLogout={handleLogout}
        />

        <main className="main-content">
          {/* 1. Dashboard Page */}
          {activeTab === 'dashboard' && (
            <Dashboard
              onNavigateNewTask={() => navigateTab('new_task')}
              onSelectTask={handleSelectTaskDetails}
            />
          )}

          {/* 2. New Task Page */}
          {activeTab === 'new_task' && (
            <NewTask
              onExecute={handleExecuteTask}
              isExecuting={isExecuting}
            />
          )}

          {/* 3. Task Execution Page */}
          {activeTab === 'execution' && (
            <TaskExecution
              taskId={currentTaskId}
              taskData={currentTaskData}
              isExecuting={isExecuting}
              logs={logs}
              activeDag={activeDag}
              onStopTask={handleStopTask}
              onNavigateNewTask={() => navigateTab('new_task')}
            />
          )}

          {/* 4. Agents Page */}
          {activeTab === 'agents' && (
            <AgentMonitor />
          )}

          {/* 5. DAG Visualization Page */}
          {activeTab === 'dag' && (
            <DAGVisualizer dag={activeDag} />
          )}

          {/* 6. Task History Page */}
          {activeTab === 'history' && (
            <TaskHistory
              onSelectTask={handleSelectTaskDetails}
            />
          )}

          {/* 7. Task Details Page */}
          {activeTab === 'task_details' && (
            <TaskDetails
              taskId={selectedTaskId}
              onBack={() => navigateTab('history')}
            />
          )}

          {/* 8. Profile & Settings Page */}
          {activeTab === 'profile' && (
            <ProfileSettings onLoggedOut={() => navigateAuth('login')} />
          )}
        </main>
      </div>
    </div>
  );
}
