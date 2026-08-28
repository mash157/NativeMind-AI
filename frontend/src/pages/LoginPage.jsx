import { useState } from 'react';
import { ArrowLeft, Eye, EyeOff, Loader2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import Logo from '../components/common/Logo.jsx';

export default function LoginPage() {
  const navigate = useNavigate();
  const { login } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const canSubmit = email.trim() && password && !loading;

  async function handleSubmit(e) {
    e.preventDefault();
    if (!canSubmit) return;
    setError('');
    setLoading(true);
    try {
      await login(email.trim(), password);
      navigate('/', { replace: true });
    } catch (err) {
      setError(err.message || 'Login failed. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      {/* Aside */}
      <div className="auth-aside">
        <div className="auth-aside-content">
          <div className="auth-brand">
            <Logo size={28} />
            <span className="auth-brand-name">NativeMind</span>
          </div>

          <h1 className="auth-headline">
            Your <em>intelligence.</em>
            <br />
            Anywhere.
          </h1>
          <p className="auth-copy">
            Access AI models, analyze documents, and collaborate —
            all from one powerful interface.
          </p>
        </div>
        <div className="auth-aside-footer">
          &copy; 2026 NativeMind
        </div>
      </div>

      {/* Form */}
      <div className="auth-form-wrap">
        <div className="auth-form">
          <button className="auth-back" onClick={() => navigate('/')}>
            <ArrowLeft size={14} />
            Back to home
          </button>

          <h2>Welcome back</h2>
          <p className="auth-form-intro">
            Sign in to continue to NativeMind.
          </p>

          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="form-field">
              <label htmlFor="login-email">Email</label>
              <input
                id="login-email"
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                required
              />
            </div>

            <div className="form-field">
              <label htmlFor="login-password">Password</label>
              <div className="form-field-password">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword((v) => !v)}
                  tabIndex={-1}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button className="primary-btn" type="submit" disabled={!canSubmit}>
              {loading ? (
                <span className="btn-loading">
                  <Loader2 size={16} className="spin" />
                  Signing in…
                </span>
              ) : (
                'Sign in'
              )}
            </button>
          </form>

          <p className="auth-switch">
            Don't have an account?{' '}
            <a href="/signup" onClick={(e) => { e.preventDefault(); navigate('/signup'); }}>
              Sign up
            </a>
          </p>
        </div>
      </div>
    </div>
  );
}
