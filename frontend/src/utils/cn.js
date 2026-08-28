/**
 * Simple className joiner utility (no Tailwind dependency)
 */
export function cn(...inputs) {
  return inputs.filter(Boolean).join(" ");
}
