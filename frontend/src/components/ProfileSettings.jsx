import React, { useEffect, useState } from 'react';
import { User, Shield, Database, Trash2, Save, LogOut, Plus, CheckCircle2, AlertCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../utils/api';

export default function ProfileSettings({ onLoggedOut }) {
  const { user, updateProfile, logout } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [profileMsg, setProfileMsg] = useState('');
  const [profileErr, setProfileErr] = useState('');
  const [savingProfile, setSavingProfile] = useState(false);

  const [memoryData, setMemoryData] = useState(null);
  const [memKey, setMemKey] = useState('');
  const [memVal, setMemVal] = useState('');
  const [memMsg, setMemMsg] = useState('');

  useEffect(() => {
    setFullName(user?.full_name || '');
  }, [user]);

  useEffect(() => {
    loadMemory();
  }, []);

  const loadMemory = async () => {
    try {
      const res = await apiFetch('/api/memory');
      if (res.ok) {
        const data = await res.json();
        setMemoryData(data);
      }
    } catch {
      // ignore
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setProfileMsg('');
    setProfileErr('');
    setSavingProfile(true);
    try {
      const payload = { full_name: fullName.trim() };
      if (newPassword) {
        payload.current_password = currentPassword;
        payload.new_password = newPassword;
      }
      await updateProfile(payload);
      setCurrentPassword('');
      setNewPassword('');
      setProfileMsg('Profile updated successfully.');
    } catch (err) {
      setProfileErr(err.message || 'Failed to update profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleAddMemoryNote = async (e) => {
    e.preventDefault();
    if (!memKey.trim() || !memVal.trim()) return;
    setMemMsg('');
    try {
      const res = await apiFetch('/api/memory', {
        method: 'POST',
        body: JSON.stringify({ key: memKey.trim(), value: memVal.trim() }),
      });
      if (res.ok) {
        setMemKey('');
        setMemVal('');
        setMemMsg('Saved personal AI memory note.');
        loadMemory();
      }
    } catch {
      // ignore
    }
  };

  const handleClearMemory = async () => {
    setMemMsg('');
    try {
      const res = await apiFetch('/api/memory', { method: 'DELETE' });
      if (res.ok) {
        setMemMsg('Cleared your personal Redis & SQLite AI memory.');
        loadMemory();
      }
    } catch {
      // ignore
    }
  };

  const handleLogout = async () => {
    await logout();
    if (onLoggedOut) onLoggedOut();
  };

  const createdStr = user?.created_at ? new Date(user.created_at * 1000).toLocaleString() : 'N/A';
  const notes = memoryData?.memory?.notes || {};
  const interactions = memoryData?.memory?.recent_interactions || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', maxWidth: '980px', margin: '0 auto', width: '100%' }}>
      {/* Account Overview */}
      <div className="glass-card" style={{ padding: '1.25rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div style={{ width: '44px', height: '44px', borderRadius: '50%', background: 'var(--primary)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 600, fontSize: '1.05rem' }}>
            {(user?.full_name || 'U').charAt(0).toUpperCase()}
          </div>
          <div>
            <h2 style={{ fontSize: '1.1rem', fontWeight: 600 }}>{user?.full_name}</h2>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted-text)' }}>
              {user?.email} • ID: <code style={{ fontFamily: 'var(--font-mono)' }}>{user?.id}</code>
            </div>
            <div style={{ fontSize: '0.74rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
              Account created: {createdStr}
            </div>
          </div>
        </div>
        <button type="button" className="btn-secondary" onClick={handleLogout}>
          <LogOut size={15} /> Log Out
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.25rem' }}>
        {/* Profile Settings Form */}
        <div className="glass-card" style={{ padding: '1.25rem' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.45rem', marginBottom: '0.9rem' }}>
            <User size={16} /> Profile &amp; Security Settings
          </h3>

          {profileErr && (
            <div className="auth-alert" role="alert" style={{ marginBottom: '0.75rem' }}>
              <AlertCircle size={15} /> <span>{profileErr}</span>
            </div>
          )}
          {profileMsg && (
            <div className="auth-success" role="status" style={{ marginBottom: '0.75rem' }}>
              <CheckCircle2 size={15} /> <span>{profileMsg}</span>
            </div>
          )}

          <form onSubmit={handleSaveProfile} style={{ display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
            <div>
              <label htmlFor="prof-name" className="auth-label">Full Name</label>
              <input
                id="prof-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="auth-input"
              />
            </div>

            <div>
              <label htmlFor="prof-email" className="auth-label">Email Address</label>
              <input
                id="prof-email"
                type="email"
                disabled
                value={user?.email || ''}
                className="auth-input"
                style={{ background: 'var(--surface-soft)', color: 'var(--muted-text)' }}
              />
            </div>

            <div style={{ borderTop: '1px solid var(--hairline)', paddingTop: '0.75rem', marginTop: '0.25rem' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 600, marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                <Shield size={14} /> Change Password (Optional)
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                <input
                  type="password"
                  placeholder="Current password"
                  autoComplete="current-password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="auth-input"
                />
                <input
                  type="password"
                  placeholder="New password (min 8 chars, letter + number)"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="auth-input"
                />
              </div>
            </div>

            <button type="submit" className="btn-primary" disabled={savingProfile} style={{ alignSelf: 'flex-start' }}>
              <Save size={15} /> {savingProfile ? 'Saving...' : 'Save Changes'}
            </button>
          </form>
        </div>

        {/* Isolated AI Memory Panel */}
        <div className="glass-card" style={{ padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 600, display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <Database size={16} /> Personal AI Memory
            </h3>
            <button type="button" className="btn-secondary" style={{ padding: '0.25rem 0.65rem', fontSize: '0.75rem' }} onClick={handleClearMemory}>
              <Trash2 size={13} /> Clear Memory
            </button>
          </div>

          <div style={{ fontSize: '0.75rem', color: 'var(--muted-text)', fontFamily: 'var(--font-mono)', background: 'var(--surface-soft)', padding: '0.45rem 0.65rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--hairline)' }}>
            Redis Namespace: {memoryData?.redis_namespace || `user:${user?.id}:memory`}
          </div>

          {memMsg && (
            <div className="auth-success" role="status">
              <CheckCircle2 size={15} /> <span>{memMsg}</span>
            </div>
          )}

          <form onSubmit={handleAddMemoryNote} style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
            <input
              type="text"
              placeholder="Preference key (e.g. role)"
              value={memKey}
              onChange={(e) => setMemKey(e.target.value)}
              style={{ flex: '1 1 120px', padding: '0.4rem 0.6rem', fontSize: '0.8rem' }}
            />
            <input
              type="text"
              placeholder="Value (e.g. concise bullet points)"
              value={memVal}
              onChange={(e) => setMemVal(e.target.value)}
              style={{ flex: '2 1 180px', padding: '0.4rem 0.6rem', fontSize: '0.8rem' }}
            />
            <button type="submit" className="btn-primary" style={{ padding: '0.4rem 0.75rem', fontSize: '0.78rem' }}>
              <Plus size={14} /> Add
            </button>
          </form>

          <div>
            <div style={{ fontSize: '0.76rem', fontWeight: 600, color: 'var(--muted-text)', marginBottom: '0.35rem' }}>
              Saved Preferences ({Object.keys(notes).length})
            </div>
            {Object.keys(notes).length === 0 ? (
              <p style={{ fontSize: '0.78rem', color: 'var(--text-dim)' }}>No custom AI memory preferences saved yet.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {Object.entries(notes).map(([k, v]) => (
                  <div key={k} style={{ fontSize: '0.8rem', padding: '0.4rem 0.6rem', background: 'var(--surface-soft)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--hairline)' }}>
                    <strong>{k}:</strong> {String(v)}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <div style={{ fontSize: '0.76rem', fontWeight: 600, color: 'var(--muted-text)', marginBottom: '0.35rem' }}>
              Remembered Task Context ({interactions.length})
            </div>
            {interactions.length === 0 ? (
              <p style={{ fontSize: '0.78rem', color: 'var(--text-dim)' }}>Execute tasks or chat to build your isolated AI memory.</p>
            ) : (
              <div style={{ maxHeight: '160px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {interactions.slice().reverse().map((item, idx) => (
                  <div key={idx} style={{ fontSize: '0.76rem', padding: '0.45rem 0.6rem', background: 'var(--surface-soft)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--hairline)' }}>
                    <div style={{ fontWeight: 600 }}>{item.question}</div>
                    <div style={{ color: 'var(--muted-text)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {item.answer}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

