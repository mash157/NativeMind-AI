import { useState, useEffect } from 'react';
import { ArrowLeft } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import Logo from '../components/common/Logo.jsx';
import { getHealth, getModels } from '../services/api.js';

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

export default function GeneralSettings() {
  const navigate = useNavigate();
  const [isOnline, setIsOnline] = useState(false);
  const [currentModel, setCurrentModel] = useState('—');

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
    return () => { mounted = false; clearInterval(interval); };
  }, []);

  return (
    <div className="settings-page">
      {/* Page Header */}
      <div className="settings-page-header">
        <button className="settings-back" onClick={() => navigate('/settings')}>
          <ArrowLeft size={16} />
          <span>Settings</span>
        </button>
      </div>

      <h1>General</h1>
      <p className="settings-desc">Manage your NativeMind workspace.</p>

      {/* Hero — NativeMind Identity */}
      <div className="general-hero">
        <div className="general-hero-logo">
          <Logo size={56} />
        </div>
        <div className="general-hero-text">
          <h2>NativeMind</h2>
          <p>Your private AI workspace.</p>
        </div>
        <div className="general-hero-version">
          <span className="version-badge">v1.0.0</span>
        </div>
      </div>

      {/* Section: AI Engine */}
      <div className="settings-section">
        <h2 className="settings-section-title">AI Engine</h2>
        <SettingsCard>
          <SettingsRow label="Provider" description="AI backend runtime">
            <span className="settings-value">Ollama</span>
          </SettingsRow>
          <SettingsRow label="Connection" description="Backend connectivity status">
            <div className="settings-status">
              <StatusDot online={isOnline} />
              <span className="settings-value">{isOnline ? 'Connected' : 'Disconnected'}</span>
            </div>
          </SettingsRow>
          <SettingsRow label="Current Model" description="Active AI model for conversations">
            <span className="settings-value">{currentModel}</span>
          </SettingsRow>
          <SettingsRow label="Mode" description="Processing location">
            <span className="settings-value">Local AI</span>
          </SettingsRow>
        </SettingsCard>
      </div>

      {/* Section: About NativeMind */}
      <div className="settings-section">
        <h2 className="settings-section-title">About NativeMind</h2>
        <div className="about-card">
          <p className="about-text">
            NativeMind is a private AI workspace designed for conversation,
            coding, learning, document analysis, and intelligent workflows.
          </p>

          <div className="architecture-flow">
            <div className="arch-step">
              <span className="arch-icon">⚛</span>
              <span className="arch-label">React</span>
              <span className="arch-desc">Frontend</span>
            </div>
            <div className="arch-connector" />
            <div className="arch-step">
              <span className="arch-icon">⚡</span>
              <span className="arch-label">FastAPI</span>
              <span className="arch-desc">Backend</span>
            </div>
            <div className="arch-connector" />
            <div className="arch-step">
              <span className="arch-icon">◉</span>
              <span className="arch-label">Ollama</span>
              <span className="arch-desc">AI Runtime</span>
            </div>
            <div className="arch-connector" />
            <div className="arch-step">
              <span className="arch-icon">⬡</span>
              <span className="arch-label">Local Model</span>
              <span className="arch-desc">Inference</span>
            </div>
          </div>
        </div>
      </div>

      {/* Section: Privacy */}
      <div className="settings-section">
        <h2 className="settings-section-title">Privacy-first AI</h2>
        <SettingsCard>
          <div className="privacy-content">
            <p>
              When using local models through Ollama, AI processing happens
              on your own machine instead of sending prompts to third-party
              cloud AI providers.
            </p>
            <p className="privacy-note">
              Cloud mode sends requests to external APIs. Review your data
              handling preferences in the Privacy settings.
            </p>
          </div>
        </SettingsCard>
      </div>

      {/* Section: System Information */}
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
            <span className="settings-value">React + Vite</span>
          </SettingsRow>
          <SettingsRow label="Backend" description="API server">
            <span className="settings-value">FastAPI</span>
          </SettingsRow>
          <SettingsRow label="AI Runtime" description="Local inference engine">
            <span className="settings-value">Ollama</span>
          </SettingsRow>
        </SettingsCard>
      </div>
    </div>
  );
}
