import React, { useState, useEffect } from 'react';
import { Eye, EyeOff, LogIn, ShieldCheck, AlertCircle, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function LoginPage({ onNavigateSignup, onSuccess, initialEmail = '', infoMessage = '' }) {
  const { login, sessionNotice, clearSessionNotice } = useAuth();
  const [email, setEmail] = useState(initialEmail);
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [touched, setTouched] = useState({ email: false, password: false });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (initialEmail) {
      setEmail(initialEmail);
    }
  }, [initialEmail]);

  const emailError =
    touched.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())
      ? 'Enter an email address in the format you@example.com.'
      : '';
  const passwordError =
    touched.password && !password
      ? 'Please enter your password.'
      : '';

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting) return;
    setTouched({ email: true, password: true });
    setError('');
    clearSessionNotice();

    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim()) || !password) {
      return;
    }

    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      if (onSuccess) onSuccess(user);
    } catch (err) {
      setError(err.message || 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-header">
          <div className="auth-brand">
            <div className="brand-icon">⚡</div>
            <div>
              <div className="brand-title">DYNAAGENT</div>
              <div className="brand-badge">Multi-Agent Workspace</div>
            </div>
          </div>
          <h1 className="auth-title">Sign in to your workspace</h1>
          <p className="auth-subtitle">
            Access your personal tasks, execution history, and isolated AI memory.
          </p>
        </div>

        {infoMessage && !error && (
          <div className="auth-success" role="status">
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{infoMessage}</span>
          </div>
        )}

        {(sessionNotice || error) && (
          <div className="auth-alert" role="alert">
            <AlertCircle size={16} aria-hidden="true" />
            <span>{error || sessionNotice}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="auth-form" noValidate>
          <div className="auth-field">
            <label htmlFor="login-email" className="auth-label">
              Email address
            </label>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="username"
              spellCheck={false}
              enterKeyHint="next"
              required
              disabled={submitting}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, email: true }))}
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? 'login-email-error' : undefined}
              placeholder="you@example.com"
              className={`auth-input ${emailError ? 'is-invalid' : ''}`}
            />
            {emailError && (
              <div id="login-email-error" className="auth-field-error">
                {emailError}
              </div>
            )}
          </div>

          <div className="auth-field">
            <label htmlFor="login-password" className="auth-label">
              Password
            </label>
            <div className="auth-password-wrap">
              <input
                id="login-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                enterKeyHint="done"
                required
                disabled={submitting}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onBlur={() => setTouched((t) => ({ ...t, password: true }))}
                aria-invalid={Boolean(passwordError)}
                aria-describedby={passwordError ? 'login-password-error' : undefined}
                placeholder="Enter your password"
                className={`auth-input auth-input-pw ${passwordError ? 'is-invalid' : ''}`}
              />
              <button
                type="button"
                className="auth-pw-toggle"
                onClick={() => setShowPassword((s) => !s)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {passwordError && (
              <div id="login-password-error" className="auth-field-error">
                {passwordError}
              </div>
            )}
          </div>

          <button type="submit" className="btn-primary auth-submit-btn" disabled={submitting}>
            <LogIn size={16} />
            {submitting ? 'Signing in...' : 'Login'}
          </button>
        </form>

        <div className="auth-footer">
          <span>Don&apos;t have an account?</span>
          <button type="button" className="auth-link-btn" onClick={onNavigateSignup}>
            Create an account
          </button>
        </div>

        <div className="auth-security-note">
          <ShieldCheck size={14} aria-hidden="true" />
          <span>Protected workspace with isolated per-user Redis &amp; SQLite memory</span>
        </div>
      </div>
    </div>
  );
}
