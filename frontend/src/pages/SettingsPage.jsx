import { useState, useEffect, useRef, useCallback } from 'react';
import { ArrowLeft, User, Palette, Info, LogOut, Download, Upload, CheckCircle, AlertCircle, HardDrive, Cpu, Wifi, WifiOff, Trash2, RefreshCw, Copy, Server, Database } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useFontSize } from '../context/FontSizeContext.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import Logo from '../components/common/Logo.jsx';
import { getHealth } from '../services/api.js';
import { getSystemStatus, getStorageStats, refreshAllStatus } from '../services/systemApi.js';
import { exportAllConversations, importConversations } from '../services/backupApi.js';

const TABS = [
  { id: 'general', label: 'General', icon: User },
  { id: 'appearance', label: 'Appearance', icon: Palette },
  { id: 'about', label: 'About', icon: Info },
];

const FONT_SIZES = [
  { id: 'small', label: 'Small' },
  { id: 'medium', label: 'Medium' },
  { id: 'large', label: 'Large' },
];

function SettingsCard({ children }) {
  return <div className="settings-card">{children}</div>;
}

function SettingsRow({ label, description, children }) {
  return (
    <div className="settings-row">
      <div className="settings-row-label">
        <b>{label}</b>
        {description && <small>{description}</small>}
      </div>
      {children}
    </div>
  );
}

function StatusDot({ online }) {
  return <span className={`status-dot ${online ? 'online' : 'offline'}`} />;
}

function Toast({ message, type, onClose }) {
  useEffect(() => {
    const timer = setTimeout(onClose, 4000);
    return () => clearTimeout(timer);
  }, [onClose]);

  return (
    <div className={`toast toast-${type}`} style={{ position: 'fixed', bottom: 24, right: 24, zIndex: 1000 }}>
      {type === 'success' ? <CheckCircle size={16} /> : <AlertCircle size={16} />}
      <span>{message}</span>
    </div>
  );
}

export default function SettingsPage({ theme, onToggleTheme }) {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState('appearance');
  const { fontSize, setFontSize } = useFontSize();
  const [isOnline, setIsOnline] = useState(false);
  const [currentModel, setCurrentModel] = useState('—');
  const [exporting, setExporting] = useState(false);
  const [importing, setImporting] = useState(false);
  const [toast, setToast] = useState(null);
  const fileInputRef = useRef(null);

  // System status state
  const [systemStatus, setSystemStatus] = useState(null);
  const [storageStats, setStorageStats] = useState(null);
  const [backendHealth, setBackendHealth] = useState(null);
  const [clearing, setClearing] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [copiedCommand, setCopiedCommand] = useState(null);

  useEffect(() => {
    let mounted = true;
    async function fetchStatus() {
      try {
        const health = await getHealth();
        if (!mounted) return;
        setIsOnline(health.ollama === true);
        setCurrentModel(health.model || '—');
      } catch {
        if (mounted) setIsOnline(false);
      }
    }
    fetchStatus();
    const interval = setInterval(fetchStatus, 30000);
    return () => { mounted = false; clearInterval(interval); }
  }, []);

  // Fetch system status and storage stats
  useEffect(() => {
    let mounted = true;
    async function fetchSystemData() {
      try {
        const [status, stats, health] = await Promise.all([
          getSystemStatus().catch(() => null),
          getStorageStats().catch(() => null),
          import('../services/systemApi.js').then(m => m.getBackendHealth()).catch(() => null),
        ]);
        if (mounted) {
          if (status) setSystemStatus(status);
          if (stats) setStorageStats(stats);
          if (health) setBackendHealth(health);
        }
      } catch {
        // Keep defaults
      }
    }
    fetchSystemData();
    const interval = setInterval(fetchSystemData, 30000);
    return () => { mounted = false; clearInterval(interval); }
  }, []);

  const handleRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      const result = await refreshAllStatus();
      if (result.systemStatus) setSystemStatus(result.systemStatus);
      if (result.storageStats) setStorageStats(result.storageStats);
      if (result.backendHealth) setBackendHealth(result.backendHealth);
      setToast({ message: 'Status refreshed.', type: 'success' });
    } catch {
      setToast({ message: 'Failed to refresh status.', type: 'error' });
    } finally {
      setRefreshing(false);
    }
  }, []);

  const handleCopyCommand = useCallback(async (command) => {
    try {
      await navigator.clipboard.writeText(command);
      setCopiedCommand(command);
      setTimeout(() => setCopiedCommand(null), 2000);
      setToast({ message: 'Command copied to clipboard.', type: 'success' });
    } catch {
      setToast({ message: 'Failed to copy command.', type: 'error' });
    }
  }, []);

  const handleExportAll = async () => {
    setExporting(true);
    try {
      await exportAllConversations();
      setToast({ message: 'All conversations exported successfully.', type: 'success' });
    } catch (err) {
      setToast({ message: 'Export failed. Please try again.', type: 'error' });
    } finally {
      setExporting(false);
    }
  };

  const handleImportClick = () => {
    fileInputRef.current?.click();
  };

  const handleImportFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setImporting(true);
    try {
      const result = await importConversations(file);
      setToast({ message: result.message || 'Import completed.', type: 'success' });
    } catch (err) {
      setToast({ message: err.message || 'Import failed. Please check the file format.', type: 'error' });
    } finally {
      setImporting(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleClearAllConversations = async () => {
    if (!confirmClear) {
      setConfirmClear(true);
      return;
    }
    setClearing(true);
    try {
      // We'll import a function to clear conversations
      // For now, use the existing API pattern
      const { API_BASE_URL } = await import('../services/api.js');
      const token = localStorage.getItem('nm-auth-token');
      const resp = await fetch(`${API_BASE_URL}/api/system/clear-conversations`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ confirm: true }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to clear conversations');
      }
      const data = await resp.json();
      setToast({ message: data.message || 'All conversations cleared.', type: 'success' });
      setConfirmClear(false);
      // Refresh stats
      const stats = await getStorageStats().catch(() => null);
      if (stats) setStorageStats(stats);
    } catch (err) {
      setToast({ message: err.message || 'Failed to clear conversations.', type: 'error' });
    } finally {
      setClearing(false);
    }
  };

  const handleOpenDataFolder = async () => {
    try {
      // For local-first app, we can try to open the data folder
      // In a real desktop app this would use shell.openPath
      const { API_BASE_URL } = await import('../services/api.js');
      const token = localStorage.getItem('nm-auth-token');
      const resp = await fetch(`${API_BASE_URL}/api/system/data-folder`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (resp.ok) {
        const data = await resp.json();
        setToast({ message: `Data folder: ${data.path}`, type: 'success' });
      }
    } catch {
      setToast({ message: 'Could not open data folder.', type: 'error' });
    }
  };

  return (
    <div className="settings-page">
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}

      {/* Page Header */}
      <div className="settings-page-header">
        <button className="settings-back" onClick={() => navigate('/')}>
          <ArrowLeft size={16} />
          <span>Back to chat</span>
        </button>
      </div>

      <h1>Settings</h1>
      <p className="settings-desc">Manage your preferences and workspace.</p>

      {/* Settings Navigation */}
      <nav className="settings-nav">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            className={`settings-nav-item ${tab.id === activeTab ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <tab.icon size={16} />
            {tab.label}
          </button>
        ))}
      </nav>

      {/* General Tab */}
      {activeTab === 'general' && (
        <>
          {/* User Profile */}
          <div className="general-hero">
            <div className="general-hero-logo">
              <Logo size={56} />
            </div>
            <div className="general-hero-text">
              <h2>{user?.name || 'NativeMind'}</h2>
              <p>{user?.email || 'Your personal AI workspace powered by local AI.'}</p>
            </div>
            <div className="general-hero-version">
              <span className="version-badge">v1.0.0</span>
            </div>
          </div>

          {/* Section: Local AI / Models Status */}
          <div className="settings-section">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
              <h2 className="settings-section-title" style={{ marginBottom: 0 }}>
                <Cpu size={16} style={{ marginRight: 8, verticalAlign: 'middle' }} />
                Local AI Status
              </h2>
              <button
                className="secondary-btn"
                onClick={handleRefresh}
                disabled={refreshing}
                style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '6px 12px', fontSize: 12 }}
              >
                <RefreshCw size={14} className={refreshing ? 'spinning' : ''} />
                {refreshing ? 'Refreshing...' : 'Refresh'}
              </button>
            </div>
            <SettingsCard>
              {/* Ollama Status */}
              <SettingsRow
                label="Ollama"
                description="Local AI runtime engine"
              >
                <div className="settings-status">
                  <StatusDot online={systemStatus?.ollama_running ?? isOnline} />
                  <span className="settings-value">
                    {systemStatus?.ollama_running ? 'Running' : 'Not Running'}
                  </span>
                </div>
              </SettingsRow>

              {/* qwen3:8b Status */}
              <SettingsRow
                label="qwen3:8b"
                description="Text chat, coding, reasoning, and learning"
              >
                <div className="settings-status">
                  <StatusDot online={systemStatus?.models?.find(m => m.name === 'qwen3:8b')?.installed ?? false} />
                  <span className="settings-value">
                    {systemStatus?.models?.find(m => m.name === 'qwen3:8b')?.installed ? 'Installed' : 'Missing'}
                  </span>
                </div>
              </SettingsRow>

              {/* qwen3-vl:4b Status */}
              <SettingsRow
                label="qwen3-vl:4b"
                description="Image analysis, OCR, vision, and document understanding"
              >
                <div className="settings-status">
                  <StatusDot online={systemStatus?.models?.find(m => m.name === 'qwen3-vl:4b')?.installed ?? false} />
                  <span className="settings-value">
                    {systemStatus?.models?.find(m => m.name === 'qwen3-vl:4b')?.installed ? 'Installed' : 'Missing'}
                  </span>
                </div>
              </SettingsRow>

              {/* Backend Status */}
              <SettingsRow
                label="Backend"
                description="FastAPI server status"
              >
                <div className="settings-status">
                  <StatusDot online={backendHealth?.ok ?? false} />
                  <span className="settings-value">
                    {backendHealth?.ok ? 'Connected' : backendHealth?.status === 'unreachable' ? 'Unreachable' : 'Error'}
                  </span>
                </div>
              </SettingsRow>

              {/* Database Status */}
              <SettingsRow
                label="Database"
                description="SQLite database availability"
              >
                <div className="settings-status">
                  <StatusDot online={systemStatus?.database_ok ?? false} />
                  <span className="settings-value">
                    {systemStatus?.database_ok ? 'Available' : 'Error'}
                  </span>
                </div>
              </SettingsRow>

              {/* Connection */}
              <SettingsRow
                label="Connection"
                description="Backend-to-AI connectivity"
              >
                <div className="settings-status">
                  <StatusDot online={isOnline} />
                  <span className="settings-value">
                    {isOnline ? 'Connected' : 'Disconnected'}
                  </span>
                </div>
              </SettingsRow>

              {/* Mode */}
              <SettingsRow
                label="Processing Mode"
                description="Where AI inference runs"
              >
                <span className="settings-value">Local Only</span>
              </SettingsRow>

              {/* Missing model guidance */}
              {systemStatus?.models && systemStatus.models.some(m => !m.installed) && (
                <div className="settings-hint" style={{
                  padding: '12px 16px',
                  background: 'var(--bg-tertiary)',
                  borderRadius: 8,
                  marginTop: 8,
                  fontSize: 'var(--font-size-caption, 12px)',
                  color: 'var(--text-secondary)',
                  lineHeight: 1.5,
                }}>
                  <strong style={{ color: 'var(--text-primary)' }}>Installation Required</strong>
                  <br />
                  {!systemStatus.models.find(m => m.name === 'qwen3:8b')?.installed && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4 }}>
                      <span>Run:</span>
                      <code style={{ background: 'var(--bg-secondary)', padding: '2px 6px', borderRadius: 4 }}>ollama pull qwen3:8b</code>
                      <button
                        onClick={() => handleCopyCommand('ollama pull qwen3:8b')}
                        style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-secondary)', padding: 2 }}
                        title="Copy command"
                      >
                        {copiedCommand === 'ollama pull qwen3:8b' ? <CheckCircle size={12} /> : <Copy size={12} />}
                      </button>
                    </div>
                  )}
                  {!systemStatus.models.find(m => m.name === 'qwen3-vl:4b')?.installed && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4 }}>
                      <span>For image analysis:</span>
                      <code style={{ background: 'var(--bg-secondary)', padding: '2px 6px', borderRadius: 4 }}>ollama pull qwen3-vl:4b</code>
                      <button
                        onClick={() => handleCopyCommand('ollama pull qwen3-vl:4b')}
                        style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-secondary)', padding: 2 }}
                        title="Copy command"
                      >
                        {copiedCommand === 'ollama pull qwen3-vl:4b' ? <CheckCircle size={12} /> : <Copy size={12} />}
                      </button>
                    </div>
                  )}
                </div>
              )}
            </SettingsCard>
          </div>

          {/* Section: Storage Management */}
          <div className="settings-section">
            <h2 className="settings-section-title">
              <HardDrive size={16} style={{ marginRight: 8, verticalAlign: 'middle' }} />
              Storage
            </h2>
            <SettingsCard>
              <SettingsRow
                label="Conversations"
                description="Total conversations stored locally"
              >
                <span className="settings-value">
                  {storageStats?.conversation_count ?? '—'}
                </span>
              </SettingsRow>
              <SettingsRow
                label="Messages"
                description="Total messages across all conversations"
              >
                <span className="settings-value">
                  {storageStats?.message_count ?? '—'}
                </span>
              </SettingsRow>
              <SettingsRow
                label="Database Size"
                description="SQLite database file size"
              >
                <span className="settings-value">
                  {storageStats?.database_size_human ?? '—'}
                </span>
              </SettingsRow>
              <SettingsRow
                label="Data Folder"
                description="Location of your local data"
              >
                <span className="settings-value" style={{
                  fontSize: 'var(--font-size-caption, 12px)',
                  color: 'var(--text-muted)',
                  maxWidth: 200,
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                  display: 'block',
                }}>
                  {storageStats?.storage_dir ?? '—'}
                </span>
              </SettingsRow>
            </SettingsCard>

            {/* Storage Actions */}
            <SettingsCard>
              <SettingsRow
                label="Export All Data"
                description="Download a complete JSON backup of all conversations"
              >
                <button
                  className="primary-btn"
                  onClick={handleExportAll}
                  disabled={exporting}
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
                >
                  <Download size={14} />
                  {exporting ? 'Exporting...' : 'Export All'}
                </button>
              </SettingsRow>
              <SettingsRow
                label="Import Backup"
                description="Restore conversations from a NativeMind JSON backup"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".json"
                  onChange={handleImportFile}
                  style={{ display: 'none' }}
                />
                <button
                  className="primary-btn"
                  onClick={handleImportClick}
                  disabled={importing}
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
                >
                  <Upload size={14} />
                  {importing ? 'Importing...' : 'Import'}
                </button>
              </SettingsRow>
              <SettingsRow
                label="Clear All Conversations"
                description="Permanently delete all conversations and messages"
              >
                <button
                  className={confirmClear ? 'danger-btn' : 'secondary-btn'}
                  onClick={handleClearAllConversations}
                  disabled={clearing}
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
                >
                  <Trash2 size={14} />
                  {confirmClear ? 'Click again to confirm' : clearing ? 'Clearing...' : 'Clear All'}
                </button>
              </SettingsRow>
              {confirmClear && (
                <div style={{
                  padding: '8px 12px',
                  background: 'rgba(239, 68, 68, 0.1)',
                  borderRadius: 6,
                  fontSize: 'var(--font-size-caption, 12px)',
                  color: '#ef4444',
                  marginTop: 4,
                }}>
                  This will permanently delete all {storageStats?.conversation_count ?? 0} conversations and {storageStats?.message_count ?? 0} messages. This cannot be undone.
                  <button
                    onClick={() => setConfirmClear(false)}
                    style={{
                      marginLeft: 12,
                      background: 'none',
                      border: 'none',
                      color: 'var(--text-secondary)',
                      cursor: 'pointer',
                      textDecoration: 'underline',
                    }}
                  >
                    Cancel
                  </button>
                </div>
              )}
            </SettingsCard>
          </div>

          {/* Section: Technology Stack */}
          <div className="settings-section">
            <h2 className="settings-section-title">Technology</h2>
            <SettingsCard>
              <SettingsRow label="Frontend" description="UI framework">
                <span className="settings-value">React + Vite</span>
              </SettingsRow>
              <SettingsRow label="Backend" description="API server">
                <span className="settings-value">FastAPI + Python</span>
              </SettingsRow>
              <SettingsRow label="AI Runtime" description="Local inference engine">
                <span className="settings-value">Ollama</span>
              </SettingsRow>
              <SettingsRow label="Storage" description="Local database">
                <span className="settings-value">SQLite (local file)</span>
              </SettingsRow>
            </SettingsCard>
          </div>

          {/* Section: Account */}
          <div className="settings-section">
            <h2 className="settings-section-title">Account</h2>
            <SettingsCard>
              <SettingsRow label="Sign Out" description="End your current session">
                <button className="danger-btn" onClick={logout} style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <LogOut size={14} />
                  Logout
                </button>
              </SettingsRow>
            </SettingsCard>
          </div>
        </>
      )}

      {/* Appearance Tab */}
      {activeTab === 'appearance' && (
        <>
          <div className="settings-section">
            <h2 className="settings-section-title">Theme</h2>
            <div className="settings-card">
              <div className="settings-row">
                <div className="settings-row-label">
                  <b>Color Theme</b>
                  <small>Switch between dark and light appearance</small>
                </div>
                <div className="segmented">
                  <button
                    className={`segmented-btn ${theme === 'dark' ? 'active' : ''}`}
                    onClick={() => theme !== 'dark' && onToggleTheme?.()}
                  >
                    Dark
                  </button>
                  <button
                    className={`segmented-btn ${theme === 'light' ? 'active' : ''}`}
                    onClick={() => theme !== 'light' && onToggleTheme?.()}
                  >
                    Light
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="settings-section">
            <h2 className="settings-section-title">Typography</h2>
            <div className="settings-card">
              <div className="settings-row">
                <div className="settings-row-label">
                  <b>Font Size</b>
                  <small>Adjust the text size across NativeMind</small>
                </div>
                <div className="segmented">
                  {FONT_SIZES.map(({ id, label }) => (
                    <button
                      key={id}
                      className={`segmented-btn ${fontSize === id ? 'active' : ''}`}
                      onClick={() => setFontSize(id)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Live preview */}
            <div className="settings-preview">
              <span className="settings-preview-label">Preview</span>
              <p className="settings-preview-text">
                NativeMind makes AI feel simple. The quick brown fox jumps over the lazy dog.
              </p>
            </div>
          </div>
        </>
      )}

      {/* About Tab */}
      {activeTab === 'about' && (
        <>
          {/* Hero */}
          <div className="general-hero">
            <div className="general-hero-logo">
              <Logo size={56} />
            </div>
            <div className="general-hero-text">
              <h2>NativeMind</h2>
              <p>Your Intelligence. Anywhere.</p>
            </div>
            <div className="general-hero-version">
              <span className="version-badge">v1.0.0</span>
            </div>
          </div>

          {/* About */}
          <div className="settings-section">
            <h2 className="settings-section-title">About NativeMind</h2>
            <div className="about-card">
              <p className="about-text">
                NativeMind is a private AI workspace designed for conversation,
                coding, learning, document analysis, and intelligent workflows.
                It supports local AI processing through Ollama, keeping your data
                on your own machine.
              </p>

              <div className="architecture-flow">
                <div className="arch-step">
                  <span className="arch-icon">&#x269B;</span>
                  <span className="arch-label">React</span>
                  <span className="arch-desc">Frontend</span>
                </div>
                <div className="arch-connector" />
                <div className="arch-step">
                  <span className="arch-icon">&#x26A1;</span>
                  <span className="arch-label">FastAPI</span>
                  <span className="arch-desc">Backend</span>
                </div>
                <div className="arch-connector" />
                <div className="arch-step">
                  <span className="arch-icon">&#x25C9;</span>
                  <span className="arch-label">Ollama</span>
                  <span className="arch-desc">AI Runtime</span>
                </div>
                <div className="arch-connector" />
                <div className="arch-step">
                  <span className="arch-icon">&#x2B21;</span>
                  <span className="arch-label">Qwen3</span>
                  <span className="arch-desc">Local Model</span>
                </div>
              </div>
            </div>
          </div>

          {/* System Information */}
          <div className="settings-section">
            <h2 className="settings-section-title">System Information</h2>
            <SettingsCard>
              <SettingsRow label="Application" description="Product name">
                <span className="settings-value">NativeMind</span>
              </SettingsRow>
              <SettingsRow label="Version" description="Current release">
                <span className="settings-value">1.0.0</span>
              </SettingsRow>
              <SettingsRow label="Frontend" description="UI framework">
                <span className="settings-value">React 19 + Vite</span>
              </SettingsRow>
              <SettingsRow label="Backend" description="API server">
                <span className="settings-value">FastAPI + Python</span>
              </SettingsRow>
              <SettingsRow label="AI Runtime" description="Local inference engine">
                <span className="settings-value">Ollama</span>
              </SettingsRow>
              <SettingsRow label="Primary Model" description="General-purpose text model">
                <span className="settings-value">Qwen3 8B</span>
              </SettingsRow>
              <SettingsRow label="Vision Model" description="Image understanding model">
                <span className="settings-value">Configurable</span>
              </SettingsRow>
              <SettingsRow label="Environment" description="Runtime mode">
                <span className="settings-value">{systemStatus?.environment || 'development'}</span>
              </SettingsRow>
            </SettingsCard>
          </div>

          {/* Privacy */}
          <div className="settings-section">
            <h2 className="settings-section-title">Privacy</h2>
            <SettingsCard>
              <div className="privacy-content">
                <p>
                  NativeMind is designed for local AI processing. Your
                  conversations and supported documents are processed
                  on your own computer using locally installed models.
                </p>
                <p>
                  When using Ollama with local models (Qwen3:8B, Qwen3-VL:4B),
                  all AI processing happens on your machine. No prompts or
                  documents are sent to external servers.
                </p>
                <p className="privacy-note">
                  NativeMind does not collect analytics, telemetry, or usage data.
                </p>
              </div>
            </SettingsCard>
          </div>
        </>
      )}
    </div>
  );
}
