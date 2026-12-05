import React, { useState, useEffect, useRef } from 'react';
import { Eye, EyeOff, UserPlus, ShieldCheck, AlertCircle, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function SignupPage({ onNavigateLogin, onRegistered }) {
  const { register } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [touched, setTouched] = useState({
    fullName: false,
    email: false,
    password: false,
    confirmPassword: false,
  });
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const redirectTimerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (redirectTimerRef.current) {
        clearTimeout(redirectTimerRef.current);
      }
    };
  }, []);

  const nameValid = fullName.trim().length >= 2;
  const emailValid = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim());
  const passwordHasLen = password.length >= 8 && new Blob([password]).size <= 72;
  const passwordHasLetterAndNum = /[A-Za-z]/.test(password) && /\d/.test(password);
  const passwordValid = passwordHasLen && passwordHasLetterAndNum;
  const confirmValid = confirmPassword.length > 0 && confirmPassword === password;

  const nameError = touched.fullName && !nameValid ? 'Enter your full name (at least 2 characters).' : '';
  const emailError = touched.email && !emailValid ? 'Enter an email address in the format you@example.com.' : '';
  const passwordError =
    touched.password && !passwordValid
      ? 'Password must be 8-72 characters and include both a letter and a number.'
      : '';
  const confirmError =
    touched.confirmPassword && !confirmValid ? 'Passwords do not match.' : '';

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting || successMessage) return;

    setTouched({ fullName: true, email: true, password: true, confirmPassword: true });
    setError('');
    setSuccessMessage('');

    if (!nameValid || !emailValid || !passwordValid || !confirmValid) {
      return;
    }

    const cleanEmail = email.trim().toLowerCase();
    setSubmitting(true);
    try {
      const result = await register(fullName.trim(), cleanEmail, password, confirmPassword);
      const registeredEmail = result?.user?.email || cleanEmail;
      setSuccessMessage('Account created successfully! Please log in to continue.');

      redirectTimerRef.current = setTimeout(() => {
        if (onRegistered) {
          onRegistered(registeredEmail);
        } else if (onNavigateLogin) {
          onNavigateLogin(registeredEmail);
        }
      }, 2000);
    } catch (err) {
      setSuccessMessage('');
      setError(err.message || 'Unable to create account.');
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
          <h1 className="auth-title">Create your account</h1>
          <p className="auth-subtitle">
            Set up your private workspace for multi-agent automation and persistent AI memory.
          </p>
        </div>

        {error && (
          <div className="auth-alert" role="alert">
            <AlertCircle size={16} aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {successMessage && (
          <div className="auth-success" role="status">
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{successMessage}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="auth-form" noValidate>
          <div className="auth-field">
            <label htmlFor="signup-name" className="auth-label">
              Full name
            </label>
            <input
              id="signup-name"
              name="full_name"
              type="text"
              autoComplete="name"
              enterKeyHint="next"
              required
              disabled={submitting || Boolean(successMessage)}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, fullName: true }))}
              aria-invalid={Boolean(nameError)}
              aria-describedby={nameError ? 'signup-name-error' : undefined}
              placeholder="Jane Doe"
              className={`auth-input ${nameError ? 'is-invalid' : ''}`}
            />
            {nameError && (
              <div id="signup-name-error" className="auth-field-error">
                {nameError}
              </div>
            )}
          </div>

          <div className="auth-field">
            <label htmlFor="signup-email" className="auth-label">
              Email address
            </label>
            <span id="signup-email-hint" className="auth-hint">
              Format: you@example.com
            </span>
            <input
              id="signup-email"
              name="email"
              type="email"
              autoComplete="username"
              spellCheck={false}
              enterKeyHint="next"
              required
              disabled={submitting || Boolean(successMessage)}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, email: true }))}
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? 'signup-email-hint signup-email-error' : 'signup-email-hint'}
              placeholder="you@example.com"
              className={`auth-input ${emailError ? 'is-invalid' : ''}`}
            />
            {emailError && (
              <div id="signup-email-error" className="auth-field-error">
                {emailError}
              </div>
            )}
          </div>

          <div className="auth-field">
            <label htmlFor="signup-password" className="auth-label">
              Password
            </label>
            <span id="signup-password-rules" className="auth-hint">
              At least 8 characters, including 1 letter and 1 number.
            </span>
            <div className="auth-password-wrap">
              <input
                id="signup-password"
                name="new-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                enterKeyHint="next"
                required
                minLength={8}
                disabled={submitting || Boolean(successMessage)}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onBlur={() => setTouched((t) => ({ ...t, password: true }))}
                aria-invalid={Boolean(passwordError)}
                aria-describedby={passwordError ? 'signup-password-rules signup-password-error' : 'signup-password-rules'}
                placeholder="Create a strong password"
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
              <div id="signup-password-error" className="auth-field-error">
                {passwordError}
              </div>
            )}
          </div>

          <div className="auth-field">
            <label htmlFor="signup-confirm" className="auth-label">
              Confirm password
            </label>
            <input
              id="signup-confirm"
              name="confirm-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              enterKeyHint="done"
              required
              disabled={submitting || Boolean(successMessage)}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              onBlur={() => setTouched((t) => ({ ...t, confirmPassword: true }))}
              aria-invalid={Boolean(confirmError)}
              aria-describedby={confirmError ? 'signup-confirm-error' : undefined}
              placeholder="Re-enter your password"
              className={`auth-input ${confirmError ? 'is-invalid' : ''}`}
            />
            {confirmError && (
              <div id="signup-confirm-error" className="auth-field-error">
                {confirmError}
              </div>
            )}
          </div>

          <button
            type="submit"
            className="btn-primary auth-submit-btn"
            disabled={submitting || Boolean(successMessage)}
          >
            <UserPlus size={16} />
            {submitting ? 'Creating Account...' : successMessage ? 'Redirecting to Login...' : 'Create Account'}
          </button>
        </form>

        <div className="auth-footer">
          <span>Already have an account?</span>
          <button
            type="button"
            className="auth-link-btn"
            onClick={() => onNavigateLogin && onNavigateLogin('')}
          >
            Sign in instead
          </button>
        </div>

        <div className="auth-security-note">
          <ShieldCheck size={14} aria-hidden="true" />
          <span>Passwords hashed with bcrypt &amp; strict user-level data isolation</span>
        </div>
      </div>
    </div>
  );
}
