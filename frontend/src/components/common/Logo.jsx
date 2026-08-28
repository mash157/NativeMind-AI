/**
 * NativeMind Logo — Open Intelligence Mark
 *
 * Concept: A bold open ring (representing the mind/intelligence)
 * with a solid core node (the processing center). The ring has
 * a clean opening that suggests the "native" connection path —
 * the bridge between local and cloud intelligence.
 *
 * The open ring is distinctive and proprietary. It communicates:
 * - Openness and accessibility (the gap)
 * - Contained intelligence (the ring)
 * - Active processing (the core node)
 * - Connection flow (the opening direction)
 *
 * Works at 16px–64px. Bold, minimal, recognizable.
 */
export default function Logo({ size = 28, className = '', color }) {
  const accent = color || 'var(--accent)';

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="NativeMind logo"
      role="img"
    >
      {/* Open ring — intelligence container with native path gap */}
      <path
        d="M16 4 A12 12 0 1 1 7.5 25.5"
        stroke={accent}
        strokeWidth="3.5"
        strokeLinecap="round"
        fill="none"
      />

      {/* Core node — processing center */}
      <circle cx="16" cy="16" r="4" fill={accent} />

      {/* Core highlight — subtle depth */}
      <circle cx="15" cy="15" r="1.5" fill="white" opacity="0.3" />

      {/* Flow indicator — energy from the opening */}
      <circle cx="7" cy="24" r="1.5" fill={accent} opacity="0.4" />
    </svg>
  );
}
