interface BrandMarkProps {
  subtitle?: string;
  className?: string;
}

export function BrandMark({ subtitle, className }: BrandMarkProps) {
  return (
    <a
      className={className ? `brand ${className}` : 'brand'}
      href="/"
      aria-label={subtitle ? `GovPulse ${subtitle} — home` : 'GovPulse AI — home'}
    >
      <span className="brand__mark" aria-hidden="true">
        <img src="/govpulse-logo.png" alt="" />
      </span>
      <span>
        GovPulse{' '}
        {subtitle ? <small>{subtitle}</small> : null}
      </span>
    </a>
  );
}
