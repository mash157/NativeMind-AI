import { Component } from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="error-boundary">
          <AlertTriangle size={48} style={{ color: 'var(--danger)', marginBottom: 'var(--space-6)' }} />
          <h2 style={{ fontSize: 'var(--font-size-section-title)', marginBottom: 'var(--space-4)' }}>
            An unexpected error occurred.
          </h2>
          <pre style={{
            padding: 'var(--space-4)',
            background: 'var(--bg-elevated)',
            borderRadius: 'var(--radius-md)',
            fontSize: 'var(--font-size-secondary)',
            color: 'var(--text-secondary)',
            overflow: 'auto',
            marginBottom: 'var(--space-6)',
            maxHeight: '300px',
            width: '100%',
            maxWidth: '500px'
          }}>
            {this.state.error?.stack}
          </pre>
          <button
            onClick={() => window.location.reload()}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 'var(--space-2)',
              padding: 'var(--space-3) var(--space-5)',
              background: 'var(--accent)',
              color: '#fff',
              borderRadius: 'var(--radius-md)',
              fontSize: 'var(--font-size-secondary)',
              fontWeight: 600
            }}
          >
            <RotateCcw size={16} />
            Reload Page
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
