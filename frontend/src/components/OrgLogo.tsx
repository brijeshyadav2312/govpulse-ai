import { useEffect, useMemo, useState } from 'react';
import { monogramMeta, safeUrl } from '../utils/format';
import { logoCacheKey, readStore, removeStore, writeStore } from '../utils/storage';

const LOGO_TIMEOUT_MS = 9000;

interface OrgLogoProps {
  organization?: string | null;
  logoUrl?: string | null;
  logoDomain?: string | null;
}

export function OrgLogo({ organization, logoUrl, logoDomain }: OrgLogoProps) {
  const { txt, fallbackCls, cleanLogo, host } = useMemo(
    () => monogramMeta(organization, logoUrl, logoDomain),
    [organization, logoUrl, logoDomain],
  );

  const chain = useMemo(() => {
    const urls: string[] = [];
    if (host) {
      urls.push(safeUrl(`/api/logo/image?domain=${encodeURIComponent(host)}`));
      const pinnedRaw = readStore(logoCacheKey(host));
      const pinned = pinnedRaw ? safeUrl(pinnedRaw) : '';
      if (pinned) urls.push(pinned);
      urls.push(`https://${host}/favicon.ico`);
      urls.push(`https://icon.horse/icon/${encodeURIComponent(host)}`);
      urls.push(`https://unavatar.io/${encodeURIComponent(host)}?fallback=false`);
    }
    if (cleanLogo && !host) urls.push(cleanLogo);
    return Array.from(new Set(urls.filter(Boolean)));
  }, [host, cleanLogo]);

  const [idx, setIdx] = useState(0);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    setIdx(0);
    setLoaded(false);
  }, [chain]);

  const currentSrc = idx < chain.length ? chain[idx] : '';

  useEffect(() => {
    if (!currentSrc || loaded) return;
    const timer = window.setTimeout(() => {
      setIdx((prev) => prev + 1);
    }, LOGO_TIMEOUT_MS);
    return () => window.clearTimeout(timer);
  }, [currentSrc, loaded]);

  return (
    <span className={fallbackCls} aria-hidden="true">
      <span className="mono__txt">{txt}</span>
      {currentSrc && (
        <img
          src={currentSrc}
          alt=""
          decoding="async"
          referrerPolicy="no-referrer"
          className={loaded ? 'is-loaded' : undefined}
          onLoad={(e) => {
            const img = e.currentTarget;
            if (img.naturalWidth > 0 && (img.naturalWidth < 8 || img.naturalHeight < 8)) {
              setLoaded(false);
              setIdx((prev) => prev + 1);
              return;
            }
            setLoaded(true);
            if (host) writeStore(logoCacheKey(host), currentSrc);
          }}
          onError={() => {
            if (host && readStore(logoCacheKey(host)) === currentSrc) {
              removeStore(logoCacheKey(host));
            }
            setLoaded(false);
            setIdx((prev) => prev + 1);
          }}
        />
      )}
    </span>
  );
}
