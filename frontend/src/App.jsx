import { BrowserRouter, Route, Routes, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext.jsx';
import { ThemeProvider, useTheme } from './context/ThemeContext.jsx';
import { FontSizeProvider } from './context/FontSizeContext.jsx';
import { ToastProvider } from './components/common/Toast.jsx';
import ErrorBoundary from './components/common/ErrorBoundary.jsx';
import ChatPage from './pages/ChatPage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import SignupPage from './pages/SignupPage.jsx';
import SettingsPage from './pages/SettingsPage.jsx';
import GeneralSettings from './pages/GeneralSettings.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';

/* ── Loading spinner shown while checking auth state ────────────────── */
function LoadingScreen() {
  return (
    <div style={{
      display: 'grid', placeItems: 'center', height: '100vh',
      background: 'var(--bg-primary)', color: 'var(--text-secondary)',
      fontFamily: 'var(--font-sans)', fontSize: 14,
    }}>
      <div style={{ textAlign: 'center' }}>
        <div className="typing-indicator" style={{ justifyContent: 'center', marginBottom: 12 }}>
          <span className="typing-dot" />
          <span className="typing-dot" />
          <span className="typing-dot" />
        </div>
        <span>Loading NativeMind…</span>
      </div>
    </div>
  );
}

/* ── Wrapper that redirects unauthenticated users to /login ─────────── */
function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return children;
}

/* ── Wrapper that redirects authenticated users away from /login,/signup */
function PublicRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  if (loading) return <LoadingScreen />;
  if (isAuthenticated) return <Navigate to="/" replace />;
  return children;
}

function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider defaultTheme="dark" switchable>
        <FontSizeProvider>
          <ToastProvider>
            <AuthProvider>
              <BrowserRouter>
                <AppRoutes />
              </BrowserRouter>
            </AuthProvider>
          </ToastProvider>
        </FontSizeProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

function AppRoutes() {
  const { theme, toggleTheme } = useTheme();

  return (
    <Routes>
      <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
      <Route path="/signup" element={<PublicRoute><SignupPage /></PublicRoute>} />
      <Route path="/" element={<ProtectedRoute><ChatPage theme={theme} onToggleTheme={toggleTheme} /></ProtectedRoute>} />
      <Route path="/settings" element={<ProtectedRoute><SettingsPage theme={theme} onToggleTheme={toggleTheme} /></ProtectedRoute>} />
      <Route path="/settings/general" element={<ProtectedRoute><GeneralSettings /></ProtectedRoute>} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export default App;
