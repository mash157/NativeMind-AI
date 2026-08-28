import Logo from '../components/common/Logo.jsx';

export default function NotFoundPage() {
  return (
    <div className="not-found">
      <Logo size={48} />
      <h1>404</h1>
      <p>The page you're looking for doesn't exist or has been moved.</p>
      <button
        className="primary-btn"
        onClick={() => (window.location.href = '/')}
      >
        Go home
      </button>
    </div>
  );
}
