import { TRUST_META } from '../constants/taxonomy';

interface TrustBadgeProps {
  trustLevel?: string;
  verificationNote?: string;
}

export function TrustBadge({ trustLevel, verificationNote }: TrustBadgeProps) {
  const trust = trustLevel ? TRUST_META[trustLevel] : undefined;
  if (!trust) return null;
  return (
    <span className={`signal ${trust.cls}`} title={verificationNote || undefined}>
      <span>{trust.label}</span>
    </span>
  );
}
