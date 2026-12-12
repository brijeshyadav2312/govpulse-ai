import { useId, type ReactNode } from 'react';

export type AvatarId =
  | 'initials'
  | 'scholar'
  | 'engineer'
  | 'officer'
  | 'analyst'
  | 'medic'
  | 'aviator'
  | 'scientist'
  | 'explorer';

type RoleId = Exclude<AvatarId, 'initials'>;

interface Palette {
  /** Backdrop: lit top-left, deep bottom-right. */
  bg: [string, string];
  /** Skin: highlight, mid tone, deep shade. */
  skin: [string, string, string];
  /** Hair: highlight, mid tone, deep shade. */
  hair: [string, string, string];
  /** Garment: light, mid, dark. */
  cloth: [string, string, string];
  /** Role accent: light, deep. */
  accent: [string, string];
  /** Metal trim: light, mid, dark. */
  metal: [string, string, string];
  eye: string;
}

const PALETTES: Record<RoleId, Palette> = {
  scholar: {
    bg: ['#8CA6FF', '#22357F'], skin: ['#FFE6CE', '#F0C29C', '#D3946A'],
    hair: ['#6B4A34', '#3B2619', '#1D120B'], cloth: ['#3A4C86', '#22305C', '#111A36'],
    accent: ['#D4385F', '#7F1233'], metal: ['#FFF1BC', '#F3C63F', '#A9781B'], eye: '#5A3A24',
  },
  engineer: {
    bg: ['#3FE3C9', '#0A6A60'], skin: ['#EBBB92', '#C98B5E', '#94582F'],
    hair: ['#3E2F26', '#241A14', '#120C08'], cloth: ['#3A4A60', '#1E293B', '#0F172A'],
    accent: ['#FFA45B', '#C2410C'], metal: ['#FFF6C9', '#FACC15', '#A16207'], eye: '#4A3220',
  },
  officer: {
    bg: ['#6FA4FF', '#1B2F72'], skin: ['#E8B68D', '#C98E62', '#9C6239'],
    hair: ['#332821', '#1E1712', '#0C0907'], cloth: ['#2B4CA8', '#1E3A8A', '#101F4D'],
    accent: ['#FFE08A', '#C99A16'], metal: ['#FFF0B3', '#F5C542', '#A9791C'], eye: '#4B3018',
  },
  analyst: {
    bg: ['#FCD34D', '#A34E08'], skin: ['#FBD9BE', '#E5B089', '#C2865F'],
    hair: ['#5A3A2C', '#38221A', '#1B0F0A'], cloth: ['#475569', '#334155', '#1E293B'],
    accent: ['#7DD3FC', '#0284C7'], metal: ['#EEF2F7', '#94A3B8', '#475569'], eye: '#5C3A22',
  },
  medic: {
    bg: ['#3DDC97', '#04664C'], skin: ['#D9A177', '#B87A50', '#8A532E'],
    hair: ['#352A26', '#201815', '#0F0B09'], cloth: ['#FFFFFF', '#E6EDF5', '#C2CDDA'],
    accent: ['#38BDF8', '#0369A1'], metal: ['#EEF2F7', '#94A3B8', '#475569'], eye: '#4A2E18',
  },
  aviator: {
    bg: ['#4CC9FF', '#064E6E'], skin: ['#E5B78E', '#C48F63', '#96612F'],
    hair: ['#322A26', '#1E1815', '#0C0A09'], cloth: ['#232F4A', '#0F172A', '#050912'],
    accent: ['#FDE047', '#B45309'], metal: ['#FFF0B3', '#F5C542', '#A9791C'], eye: '#3E2A15',
  },
  scientist: {
    bg: ['#B9A2FF', '#4C1D95'], skin: ['#C08A64', '#9A6240', '#6E4023'],
    hair: ['#3B2A38', '#241722', '#110A11'], cloth: ['#FFFFFF', '#E9EFF7', '#C8D3E1'],
    accent: ['#C4B5FD', '#6D28D9'], metal: ['#EEF2F7', '#94A3B8', '#475569'], eye: '#3A2314',
  },
  explorer: {
    bg: ['#FF8FB8', '#8E1246'], skin: ['#DCA476', '#B87C4F', '#8A5730'],
    hair: ['#4A3427', '#2C1D14', '#150C07'], cloth: ['#5B6B48', '#3B4630', '#20281A'],
    accent: ['#FBBF24', '#B45309'], metal: ['#FFEFAF', '#E7B93C', '#9C6F16'], eye: '#40280F',
  },
};

const HEAD =
  'M48 22.4C38.3 22.4 30.4 30 30.4 41.3C30.4 51.8 37.6 60.3 48 60.3C58.4 60.3 65.6 51.8 65.6 41.3C65.6 30 57.7 22.4 48 22.4Z';

function Mirror({ children }: { children: ReactNode }) {
  return <g transform="translate(96 0) scale(-1 1)">{children}</g>;
}

export function AvatarArt({ id }: { id: RoleId }) {
  const uid = `av${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
  const g = {
    bg: `${uid}-bg`, halo: `${uid}-halo`, skin: `${uid}-skin`, skinShade: `${uid}-skin-shade`,
    hair: `${uid}-hair`, hairBack: `${uid}-hair-back`, cloth: `${uid}-cloth`,
    accent: `${uid}-accent`, metal: `${uid}-metal`, shadow: `${uid}-shadow`,
    vignette: `${uid}-vignette`, glass: `${uid}-glass`, headClip: `${uid}-head-clip`,
  };
  const p = PALETTES[id];

  return (
    <svg viewBox="0 0 96 96" className="avatar-svg" aria-hidden="true">
      <defs>
        <radialGradient id={g.bg} cx="31%" cy="19%" r="96%">
          <stop offset="0%" stopColor={p.bg[0]} />
          <stop offset="62%" stopColor={p.bg[1]} />
          <stop offset="100%" stopColor={p.bg[1]} />
        </radialGradient>
        <radialGradient id={g.halo} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.3" />
          <stop offset="58%" stopColor="#FFFFFF" stopOpacity="0.08" />
          <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={g.skin} cx="36%" cy="29%" r="78%">
          <stop offset="0%" stopColor={p.skin[0]} />
          <stop offset="58%" stopColor={p.skin[1]} />
          <stop offset="100%" stopColor={p.skin[2]} />
        </radialGradient>
        <linearGradient id={g.skinShade} x1="0" y1="0" x2="0.35" y2="1">
          <stop offset="0%" stopColor={p.skin[1]} />
          <stop offset="100%" stopColor={p.skin[2]} />
        </linearGradient>
        <linearGradient id={g.hair} x1="0.25" y1="0" x2="0.7" y2="1">
          <stop offset="0%" stopColor={p.hair[0]} />
          <stop offset="44%" stopColor={p.hair[1]} />
          <stop offset="100%" stopColor={p.hair[2]} />
        </linearGradient>
        <radialGradient id={g.hairBack} cx="40%" cy="30%" r="80%">
          <stop offset="0%" stopColor={p.hair[1]} />
          <stop offset="100%" stopColor={p.hair[2]} />
        </radialGradient>
        <linearGradient id={g.cloth} x1="0.2" y1="0" x2="0.8" y2="1">
          <stop offset="0%" stopColor={p.cloth[0]} />
          <stop offset="52%" stopColor={p.cloth[1]} />
          <stop offset="100%" stopColor={p.cloth[2]} />
        </linearGradient>
        <linearGradient id={g.accent} x1="0.1" y1="0" x2="0.9" y2="1">
          <stop offset="0%" stopColor={p.accent[0]} />
          <stop offset="100%" stopColor={p.accent[1]} />
        </linearGradient>
        <linearGradient id={g.metal} x1="0.1" y1="0" x2="0.8" y2="1">
          <stop offset="0%" stopColor={p.metal[0]} />
          <stop offset="45%" stopColor={p.metal[1]} />
          <stop offset="100%" stopColor={p.metal[2]} />
        </linearGradient>
        <radialGradient id={g.shadow} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#050914" stopOpacity="0.4" />
          <stop offset="66%" stopColor="#050914" stopOpacity="0.16" />
          <stop offset="100%" stopColor="#050914" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={g.vignette} cx="50%" cy="43%" r="74%">
          <stop offset="52%" stopColor="#050914" stopOpacity="0" />
          <stop offset="100%" stopColor="#050914" stopOpacity="0.34" />
        </radialGradient>
        <linearGradient id={g.glass} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.42" />
          <stop offset="55%" stopColor="#FFFFFF" stopOpacity="0.06" />
          <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
        </linearGradient>
        <clipPath id={g.headClip}>
          <path d={HEAD} />
        </clipPath>
      </defs>

      {/* ---- backdrop ---- */}
      <rect width="96" height="96" rx="24" fill={`url(#${g.bg})`} />
      <circle cx="48" cy="39" r="34" fill={`url(#${g.halo})`} />
      <circle cx="17" cy="19" r="7.5" fill="#FFFFFF" opacity="0.07" />
      <circle cx="81" cy="27" r="4.6" fill="#FFFFFF" opacity="0.09" />
      <circle cx="73" cy="71" r="9" fill="#FFFFFF" opacity="0.045" />
      <path d="M0 26C0 11.6 11.6 0 26 0h23C35 7 16 20 8 37Z" fill="#FFFFFF" opacity="0.055" />

      {/* ---- hair behind the head ---- */}
      {id === 'scholar' && (
        <>
          <ellipse cx="48" cy="43" rx="20.6" ry="21.4" fill={`url(#${g.hairBack})`} />
          <path d="M30 37c-2.4 8.5-1.4 17.5 2 24.5 1.4 2.8 5 1.6 4-2l-2.2-22Z" fill={`url(#${g.hair})`} />
          <Mirror>
            <path d="M30 37c-2.4 8.5-1.4 17.5 2 24.5 1.4 2.8 5 1.6 4-2l-2.2-22Z" fill={`url(#${g.hair})`} />
          </Mirror>
        </>
      )}
      {id === 'analyst' && (
        <>
          <ellipse cx="48" cy="42" rx="20.2" ry="20.8" fill={`url(#${g.hairBack})`} />
          <path d="M29 39c-1.6 7-1 13.2 1.4 17.6 1.4 2.6 4.8 1.4 4-2.2L32 39Z" fill={`url(#${g.hair})`} />
          <Mirror>
            <path d="M29 39c-1.6 7-1 13.2 1.4 17.6 1.4 2.6 4.8 1.4 4-2.2L32 39Z" fill={`url(#${g.hair})`} />
          </Mirror>
        </>
      )}
      {id === 'medic' && (
        <>
          <path d="M62 33c7.6 2.2 11 10 8.6 17.6-1.4 4.8-5.4 7.2-8 5.2-2-1.6-1.8-4.8.4-9 2.2-4.2 2-9.6-.2-13.8Z" fill={`url(#${g.hair})`} />
          <circle cx="64.4" cy="39.4" r="2.6" fill={p.accent[1]} />
          <circle cx="64.4" cy="39.4" r="1.1" fill="#FFFFFF" opacity="0.35" />
        </>
      )}
      {id === 'scientist' && (
        <>
          <circle cx="64.2" cy="25.6" r="7.6" fill={`url(#${g.hairBack})`} />
          <circle cx="64.2" cy="25.6" r="4.2" fill={p.hair[2]} opacity="0.45" />
          <path d="M29.6 37c-1.4 6.4-.6 11.4 1.4 15.4 1.2 2.4 4.6 1.2 3.8-2.2L32.4 37Z" fill={`url(#${g.hair})`} />
        </>
      )}

      {/* ---- torso ---- */}
      <path
        d="M8 96C9.5 81.5 22 72.5 37.5 69.2H58.5C74 72.5 86.5 81.5 88 96Z"
        fill={`url(#${g.cloth})`}
      />
      <path d="M14.5 96C16.5 84.5 23.5 77.5 33 73.5" stroke="#FFFFFF" strokeOpacity="0.14" strokeWidth="1.7" fill="none" strokeLinecap="round" />
      <path d="M81.5 96C79.5 85.5 73.5 79 65.5 75" stroke="#050914" strokeOpacity="0.2" strokeWidth="1.8" fill="none" strokeLinecap="round" />

      {/* ---- neck ---- */}
      <path
        d="M41.9 56.4H54.1V66.9C54.1 70.8 51.6 73.2 48 73.2C44.4 73.2 41.9 70.8 41.9 66.9Z"
        fill={`url(#${g.skinShade})`}
      />
      <path d="M41.9 58C44.4 61.6 51.6 61.6 54.1 58V61.4C51.2 64.6 44.8 64.6 41.9 61.4Z" fill="#050914" opacity="0.12" />

      {/* ---- ears ---- */}
      <ellipse cx="30.4" cy="43.8" rx="2.9" ry="4.5" fill={p.skin[1]} />
      <path d="M31.6 42c-.8 1.2-.8 2.8 0 4" stroke={p.skin[2]} strokeWidth="0.9" fill="none" strokeLinecap="round" />
      <Mirror>
        <ellipse cx="30.4" cy="43.8" rx="2.9" ry="4.5" fill={p.skin[1]} />
        <path d="M31.6 42c-.8 1.2-.8 2.8 0 4" stroke={p.skin[2]} strokeWidth="0.9" fill="none" strokeLinecap="round" />
      </Mirror>

      {/* ---- head ---- */}
      <path d={HEAD} fill={`url(#${g.skin})`} />
      <ellipse cx="41.5" cy="31.4" rx="8.2" ry="4.4" fill="#FFFFFF" opacity="0.13" />
      <ellipse cx="34.6" cy="47.4" rx="4" ry="6" fill={p.skin[2]} opacity="0.17" />
      <Mirror>
        <ellipse cx="34.6" cy="47.4" rx="4" ry="6" fill={p.skin[2]} opacity="0.17" />
      </Mirror>
      <ellipse cx="48" cy="57.6" rx="4.6" ry="2" fill={p.skin[2]} opacity="0.14" />

      {/* ---- chin shadow on the neck ---- */}
      <ellipse cx="48" cy="63.6" rx="10" ry="3.2" fill={`url(#${g.shadow})`} />

      {/* ---- clothing: scholar / engineer / officer / analyst ---- */}
      {id === 'scholar' && (
        <g>
          <path d="M40.6 69.2 48 80 55.4 69.2 59 70.8 48 91 37 70.8Z" fill="#F4F6FB" />
          <path d="M36.4 69.6 46.6 83.2 42 96 28.8 96 33.2 77.2Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M36.4 69.6 46.6 83.2 42 96 28.8 96 33.2 77.2Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M37.6 70.4 43.2 73 40.2 96 34 96Z" fill="#9F1239" />
          <path d="M58.4 70.4 52.8 73 55.8 96 62 96Z" fill="#9F1239" />
          <path d="M38.6 74.6 42.8 76.4" stroke="#E11D48" strokeWidth="0.9" opacity="0.7" strokeLinecap="round" />
          <path d="M57.4 74.6 53.2 76.4" stroke="#E11D48" strokeWidth="0.9" opacity="0.7" strokeLinecap="round" />
          <circle cx="48" cy="85" r="1" fill="#F5C542" />
          <circle cx="48" cy="90" r="1" fill="#F5C542" />
        </g>
      )}
      {id === 'engineer' && (
        <g>
          <path d="M34 69.6 48 82 62 69.6 66 72 60 96 36 96 30 72Z" fill={`url(#${g.cloth})`} />
          <path d="M40 69.4 48 77 41 80 36 72Z" fill="#0F172A" />
          <path d="M56 69.4 48 77 55 80 60 72Z" fill="#0F172A" />
          <path d="M31 72 44 69.4 46.5 96 29 96Z" fill={`url(#${g.accent})`} />
          <path d="M65 72 52 69.4 49.5 96 67 96Z" fill={`url(#${g.accent})`} />
          <path d="M29.7 81.4 45.6 80.4 46 84 29.4 85Z" fill="#E8EEF7" opacity="0.94" />
          <path d="M66.3 81.4 50.4 80.4 50 84 66.6 85Z" fill="#E8EEF7" opacity="0.94" />
          <path d="M48 73V96" stroke="#7C2D12" strokeWidth="1.1" />
          <circle cx="48" cy="76.1" r="1.3" fill="#FDE68A" />
          <path d="M33 73.3 42.4 71.6" stroke="#FFFFFF" strokeOpacity="0.4" strokeWidth="1" strokeLinecap="round" />
          <path d="M63 73.3 53.6 71.6" stroke="#FFFFFF" strokeOpacity="0.4" strokeWidth="1" strokeLinecap="round" />
        </g>
      )}
      {id === 'officer' && (
        <g>
          <path d="M40.8 69.2 48 81 55.2 69.2 59 71 48 93 37 71Z" fill="#F8FAFC" />
          <path d="M46.4 71.4H49.6L51 74.8 49.6 83.4 48 85.3 46.4 83.4 45 74.8Z" fill="#0F172A" />
          <path d="M47.2 76.6H48.8V82.2H47.2Z" fill="#F5C542" opacity="0.85" />
          <path d="M36 69.4 46.6 84 42.6 96 29 96 33 77.4Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M36 69.4 46.6 84 42.6 96 29 96 33 77.4Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M36.6 70.4 45.6 83" stroke="#FFFFFF" strokeOpacity="0.22" strokeWidth="0.9" />
          <Mirror><path d="M36.6 70.4 45.6 83" stroke="#FFFFFF" strokeOpacity="0.22" strokeWidth="0.9" /></Mirror>
          <path d="M61.8 84.4 66.4 82.4 67.2 86.8 62.6 87.6Z" fill="#F8FAFC" />
          <circle cx="57.2" cy="81.4" r="1.3" fill={`url(#${g.metal})`} />
          <path d="M31.6 74.8 38.8 72.8" stroke="#F5C542" strokeWidth="1.5" strokeLinecap="round" opacity="0.9" />
          <Mirror><path d="M31.6 74.8 38.8 72.8" stroke="#F5C542" strokeWidth="1.5" strokeLinecap="round" opacity="0.9" /></Mirror>
        </g>
      )}
      {id === 'analyst' && (
        <g>
          <path d="M40.8 69.2 48 80 55.2 69.2 59.6 71 48 91 36.4 71Z" fill="#DBEAFE" />
          <path d="M40.4 69.4 48 76.4 44 80.4 36.4 72.4Z" fill="#F8FAFC" />
          <path d="M55.6 69.4 48 76.4 52 80.4 59.6 72.4Z" fill="#F8FAFC" />
          <path d="M35.4 69.4 46 83.6 42 96 28.4 96 32.4 77Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M35.4 69.4 46 83.6 42 96 28.4 96 32.4 77Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M36 70.4 45 82" stroke="#FFFFFF" strokeOpacity="0.2" strokeWidth="0.9" />
          <Mirror><path d="M36 70.4 45 82" stroke="#FFFFFF" strokeOpacity="0.2" strokeWidth="0.9" /></Mirror>
          <path d="M44.8 71.4C46 73 50 73 51.2 71.4" stroke={`url(#${g.metal})`} strokeWidth="1" fill="none" />
          <circle cx="48" cy="74.2" r="1.1" fill={`url(#${g.metal})`} />
        </g>
      )}
      {/* ---- clothing: medic / aviator / scientist / explorer ---- */}
      {id === 'medic' && (
        <g>
          <path d="M40 69.2 48 82 56 69.2 60 71 48 94 36 71Z" fill="#0E7490" />
          <path d="M36 69.4 47 84 43 96 29 96 33 77Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M36 69.4 47 84 43 96 29 96 33 77Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M36.4 70.4 46 83" stroke="#94A3B8" strokeOpacity="0.55" strokeWidth="0.9" />
          <Mirror><path d="M36.4 70.4 46 83" stroke="#94A3B8" strokeOpacity="0.55" strokeWidth="0.9" /></Mirror>
          <rect x="57.6" y="77.4" width="8.6" height="10.2" rx="1.4" fill="#F8FAFC" stroke="#CBD5E1" strokeWidth="0.7" />
          <path d="M59 77.8H64.6" stroke="#38BDF8" strokeWidth="1.5" strokeLinecap="round" />
          <circle cx="48" cy="86" r="0.9" fill="#94A3B8" />
          <circle cx="48" cy="91" r="0.9" fill="#94A3B8" />
          <path d="M40 70C37.4 78 37.8 85.6 43.4 88.6" stroke="#0EA5E9" strokeWidth="2.1" fill="none" strokeLinecap="round" />
          <path d="M56 70C58.6 78 58.2 85.6 52.6 88.6" stroke="#0EA5E9" strokeWidth="2.1" fill="none" strokeLinecap="round" />
          <circle cx="48" cy="89.2" r="3.2" fill={`url(#${g.metal})`} />
          <circle cx="48" cy="89.2" r="1.9" fill="#E8EEF7" />
          <circle cx="48" cy="89.2" r="0.7" fill="#64748B" />
          <circle cx="40" cy="69.6" r="1.2" fill="#0284C7" />
          <circle cx="56" cy="69.6" r="1.2" fill="#0284C7" />
        </g>
      )}
      {id === 'aviator' && (
        <g>
          <path d="M40.8 69.2 48 81 55.2 69.2 59 71 48 93 37 71Z" fill="#F8FAFC" />
          <path d="M46.4 71.4H49.6L51 74.8 49.6 83.4 48 85.3 46.4 83.4 45 74.8Z" fill="#0B1220" />
          <path d="M36 69.4 46.6 84 42.6 96 29 96 33 77.4Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M36 69.4 46.6 84 42.6 96 29 96 33 77.4Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M36.6 70.4 45.6 83" stroke="#FFFFFF" strokeOpacity="0.18" strokeWidth="0.9" />
          <Mirror><path d="M36.6 70.4 45.6 83" stroke="#FFFFFF" strokeOpacity="0.18" strokeWidth="0.9" /></Mirror>
          <g stroke="#F5C542" strokeWidth="1.1" strokeLinecap="round">
            <path d="M31.6 75 38.6 73.1" /><path d="M31.9 77.6 38.9 75.6" />
            <path d="M64.4 75 57.4 73.1" /><path d="M64.1 77.6 57.1 75.6" />
          </g>
          <path d="M54.6 82.6C57 81 60.2 81 62.6 82.6 60.2 84 57 84 54.6 82.6Z" fill={`url(#${g.metal})`} />
          <circle cx="58.6" cy="82.6" r="1" fill="#FFF8DB" />
        </g>
      )}
      {id === 'scientist' && (
        <g>
          <path d="M40 69.2 48 81 56 69.2 60 71 48 94 36 71Z" fill="#DBEAFE" />
          <path d="M36 69.4 47 84 43 96 29 96 33 77Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M36 69.4 47 84 43 96 29 96 33 77Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M36.4 70.4 46 83" stroke="#94A3B8" strokeOpacity="0.6" strokeWidth="0.9" />
          <Mirror><path d="M36.4 70.4 46 83" stroke="#94A3B8" strokeOpacity="0.6" strokeWidth="0.9" /></Mirror>
          <rect x="57.2" y="77" width="8" height="11" rx="1.4" fill="#F8FAFC" stroke="#CBD5E1" strokeWidth="0.7" />
          <rect x="58.2" y="78" width="6" height="4" rx="0.8" fill="#C4B5FD" />
          <path d="M58.6 84.2H63.6" stroke="#94A3B8" strokeWidth="0.7" />
          <path d="M58.6 85.8H62" stroke="#94A3B8" strokeWidth="0.7" />
          <path d="M56.9 76.6 58.1 77.6" stroke="#64748B" strokeWidth="0.8" />
          <rect x="31.8" y="79" width="1.7" height="7" rx="0.85" fill="#6D28D9" />
          <circle cx="48" cy="87" r="0.9" fill="#94A3B8" />
          <circle cx="48" cy="92" r="0.9" fill="#94A3B8" />
        </g>
      )}
      {id === 'explorer' && (
        <g>
          <path d="M41 69.2 48 79 55 69.2 59 71 48 92 37 71Z" fill="#D6C2A0" />
          <path d="M34 69 46.5 77 47.5 96 27 96 30.5 75Z" fill={`url(#${g.cloth})`} />
          <Mirror><path d="M34 69 46.5 77 47.5 96 27 96 30.5 75Z" fill={`url(#${g.cloth})`} /></Mirror>
          <path d="M35.5 69.5 45 75.5 40 80 32.5 72Z" fill="#46523A" />
          <path d="M60.5 69.5 51 75.5 56 80 63.5 72Z" fill="#46523A" />
          <path d="M38.5 70C41 75.5 44.3 78.5 48 78.5S55 75.5 57.5 70L60 73C57.5 79.5 53.5 83 48 83S38.5 79.5 36 73Z" fill="#9F1239" />
          <path d="M52.5 77.5C53.9 82.5 55.5 88 56.7 93L52.3 94.2C51.2 89.4 50 84 48.9 79Z" fill="#881337" />
          <path d="M39.5 72C42.5 75.4 44.9 76.6 48 76.6" stroke="#E11D48" strokeWidth="0.8" opacity="0.55" fill="none" />
          <path d="M32 83.5H40.5V90C37.7 91.2 34.8 91.2 32 90Z" fill="#46523A" />
          <path d="M32 83.5H40.5" stroke="#76845E" strokeWidth="0.9" />
          <circle cx="63.5" cy="84" r="3.4" fill={`url(#${g.metal})`} />
          <circle cx="63.5" cy="84" r="2.4" fill="#F8FAFC" />
          <path d="M63.5 82.2 64.2 84 63.5 85.8 62.8 84Z" fill="#B91C1C" />
        </g>
      )}
      <ellipse cx="48" cy="72" rx="13" ry="4.5" fill={`url(#${g.shadow})`} opacity="0.5" />
      {/* ---- stubble ---- */}
      {(id === 'engineer' || id === 'explorer') && (
        <path
          d="M32.8 45.5C34 55 39.5 60.5 48 60.5S62 55 63.2 45.5C62.2 54.6 56.4 58.6 48 58.6S33.8 54.6 32.8 45.5Z"
          fill={p.hair[2]}
          opacity={id === 'explorer' ? '0.28' : '0.16'}
        />
      )}

      {/* ---- front hair ---- */}
      {id === 'scholar' && (
        <>
          <path d="M30.6 36.2C31.2 27.6 37.4 23.6 45 24.4c6.4.7 11.4 4.4 12.4 11.8-3.2-3.8-7.4-5.6-12.2-5.6-4.4 0-8 2-10.6 5.6Z" fill={`url(#${g.hair})`} />
          <path d="M36 28.6c4.6-3.2 11.6-3.2 16-.4" stroke={p.hair[0]} strokeWidth="1.3" opacity="0.55" fill="none" strokeLinecap="round" />
        </>
      )}
      {id === 'engineer' && (
        <>
          <path d="M30.2 37.6c-.8-8.6 6-13.2 17.8-13.2s18.6 4.6 17.8 13.2c-1.6-5.8-7.2-8.8-17.8-8.8s-16.2 3-17.8 8.8Z" fill={`url(#${g.hair})`} />
          <path d="M30.6 39.4c.3 3 .9 5.2 1.7 6.8" stroke={p.hair[1]} strokeWidth="2.2" strokeLinecap="round" />
          <Mirror><path d="M30.6 39.4c.3 3 .9 5.2 1.7 6.8" stroke={p.hair[1]} strokeWidth="2.2" strokeLinecap="round" /></Mirror>
        </>
      )}
      {id === 'officer' && (
        <>
          <path d="M30 38.2c-.8-10 5-16.2 18-16.2s18.8 6.2 18 16.2c-1.4-7.4-7-11.4-18-11.4S31.4 30.8 30 38.2Z" fill={`url(#${g.hair})`} />
          <path d="M34.6 30.4c4.2-4.8 14.6-6.2 20.8-2.2-5.6-1.8-14.4-1-20.8 2.2Z" fill={p.hair[0]} opacity="0.5" />
          <path d="M30.4 39.6c.2 2.8.8 5 1.6 6.4" stroke={p.hair[1]} strokeWidth="2" strokeLinecap="round" />
          <Mirror><path d="M30.4 39.6c.2 2.8.8 5 1.6 6.4" stroke={p.hair[1]} strokeWidth="2" strokeLinecap="round" /></Mirror>
        </>
      )}
      {id === 'analyst' && (
        <>
          <path d="M30.4 38.6C30 28.2 37 23.2 48 23.2s18 5 17.6 15.4c-2-6.4-6.8-9.8-13.6-9.8-3.4 0-6.4.8-9 2.2-3-1.2-6.2-.8-8.8 1-1.4 1.1-2.6 2.4-3.8 6.6Z" fill={`url(#${g.hair})`} />
          <path d="M35.8 29.2c5-2.8 12.6-3 18-.6" stroke={p.hair[0]} strokeWidth="1.3" opacity="0.5" fill="none" strokeLinecap="round" />
        </>
      )}
      {id === 'medic' && (
        <>
          <path d="M30.2 38.2c-.6-10 6.2-16.2 17.8-16.2s18.4 6.2 17.8 16.2c-2-7.4-8-11-17.8-11s-15.8 3.6-17.8 11Z" fill={`url(#${g.hair})`} />
          <path d="M34.8 29c4.4-3.6 12.4-4.2 17.8-1.2" stroke={p.hair[0]} strokeWidth="1.2" opacity="0.55" fill="none" strokeLinecap="round" />
        </>
      )}
      {id === 'aviator' && (
        <>
          <path d="M30 38c-.6-9.8 5.4-15.8 18-15.8s18.6 6 18 15.8c-1.8-7-7.4-10.8-18-10.8S31.8 31 30 38Z" fill={`url(#${g.hair})`} />
          <path d="M30.6 39.8c.3 2.6.9 4.6 1.6 6" stroke={p.hair[1]} strokeWidth="2" strokeLinecap="round" />
          <Mirror><path d="M30.6 39.8c.3 2.6.9 4.6 1.6 6" stroke={p.hair[1]} strokeWidth="2" strokeLinecap="round" /></Mirror>
        </>
      )}
      {id === 'scientist' && (
        <>
          <path d="M30 38.4c-.8-10.2 6-16.4 18-16.4s18.8 6.2 18 16.4c-2.2-7.4-8-11.2-18-11.2S32.2 31 30 38.4Z" fill={`url(#${g.hair})`} />
          <path d="M34.6 29.2c4.4-3.6 12.4-4.2 17.8-1.4" stroke={p.hair[0]} strokeWidth="1.2" opacity="0.5" fill="none" strokeLinecap="round" />
          <path d="M66.4 39.2c.6 3.4-.2 6.4-1.6 8.6" stroke={p.hair[1]} strokeWidth="1.6" strokeLinecap="round" />
        </>
      )}
      {id === 'explorer' && (
        <>
          <path d="M29.6 36.4c1.4-5.8 4.8-8.8 9.2-9.4-2.4 2-3.6 4.4-3.8 7.4-.2 2.6.4 4.8.4 4.8Z" fill={`url(#${g.hair})`} />
          <Mirror><path d="M29.6 36.4c1.4-5.8 4.8-8.8 9.2-9.4-2.4 2-3.6 4.4-3.8 7.4-.2 2.6.4 4.8.4 4.8Z" fill={`url(#${g.hair})`} /></Mirror>
        </>
      )}

      {/* ---- face ---- */}
      <ellipse cx="36.2" cy="47.6" rx="3.2" ry="2" fill="#E8674F" opacity="0.13" />
      <Mirror><ellipse cx="36.2" cy="47.6" rx="3.2" ry="2" fill="#E8674F" opacity="0.13" /></Mirror>
      <path d="M36.4 37.4c2-1.6 4.9-1.8 7.1-.5" stroke={p.hair[2]} strokeWidth="1.5" strokeLinecap="round" fill="none" />
      <Mirror><path d="M36.4 37.4c2-1.6 4.9-1.8 7.1-.5" stroke={p.hair[2]} strokeWidth="1.5" strokeLinecap="round" fill="none" /></Mirror>
      <path d="M36.9 38.9c2.2-1.8 5.2-1.8 7.4 0" stroke={p.skin[2]} strokeWidth="2" opacity="0.18" fill="none" strokeLinecap="round" />
      <Mirror><path d="M36.9 38.9c2.2-1.8 5.2-1.8 7.4 0" stroke={p.skin[2]} strokeWidth="2" opacity="0.18" fill="none" strokeLinecap="round" /></Mirror>
      <ellipse cx="41.2" cy="41.7" rx="3.8" ry="2.35" fill="#FFFFFF" opacity="0.94" />
      <Mirror><ellipse cx="41.2" cy="41.7" rx="3.8" ry="2.35" fill="#FFFFFF" opacity="0.94" /></Mirror>
      <circle cx="41.5" cy="41.8" r="1.95" fill={p.eye} />
      <Mirror><circle cx="41.5" cy="41.8" r="1.95" fill={p.eye} /></Mirror>
      <circle cx="41.5" cy="41.8" r="0.9" fill="#171008" />
      <Mirror><circle cx="41.5" cy="41.8" r="0.9" fill="#171008" /></Mirror>
      <circle cx="42.25" cy="41.1" r="0.58" fill="#FFFFFF" />
      <Mirror><circle cx="42.25" cy="41.1" r="0.58" fill="#FFFFFF" /></Mirror>
      <path d="M37.4 40.8c2.2-2 5.4-2 7.6 0" stroke={p.hair[2]} strokeWidth="0.95" opacity="0.6" fill="none" strokeLinecap="round" />
      <Mirror><path d="M37.4 40.8c2.2-2 5.4-2 7.6 0" stroke={p.hair[2]} strokeWidth="0.95" opacity="0.6" fill="none" strokeLinecap="round" /></Mirror>
      <path d="M38 43.9c2-1.1 4.6-1.1 6.6 0" stroke={p.skin[2]} strokeWidth="1.1" opacity="0.18" fill="none" strokeLinecap="round" />
      <Mirror><path d="M38 43.9c2-1.1 4.6-1.1 6.6 0" stroke={p.skin[2]} strokeWidth="1.1" opacity="0.18" fill="none" strokeLinecap="round" /></Mirror>
      <path d="M47.2 42.9c-.7 2.2-.8 3.7 0 4.7" stroke={p.skin[2]} strokeWidth="1" opacity="0.5" fill="none" strokeLinecap="round" />
      <path d="M47.3 47.8c.9.9 2.3.9 3.2 0" stroke={p.skin[2]} strokeWidth="1" opacity="0.42" fill="none" strokeLinecap="round" />
      <circle cx="48.2" cy="47.1" r="0.7" fill="#FFFFFF" opacity="0.2" />
      <ellipse cx="48" cy="44.6" rx="1.1" ry="2.2" fill="#FFFFFF" opacity="0.09" />
      <path d="M43.4 51.7c2.6-1.5 5.6-1.5 8.2 0-1.8 2.8-6.4 2.8-8.2 0Z" fill="#B4614F" />
      <path d="M45.2 52.1c1.6-.7 3.6-.7 5.2 0" stroke="#F2AC94" strokeWidth="0.8" fill="none" strokeLinecap="round" />
      <ellipse cx="48" cy="57" rx="2.4" ry="1.1" fill="#FFFFFF" opacity="0.08" />

      {(id === 'scholar' || id === 'analyst' || id === 'medic') && (
        <>
          <circle cx="30.5" cy="48.6" r="1.15" fill={`url(#${g.metal})`} />
          <Mirror><circle cx="30.5" cy="48.6" r="1.15" fill={`url(#${g.metal})`} /></Mirror>
        </>
      )}
      {id === 'analyst' && (
        <g>
          <g fill="#FFFFFF" fillOpacity="0.07" stroke={`url(#${g.metal})`} strokeWidth="1.15">
            <rect x="34.4" y="37.8" width="13" height="8.8" rx="4.4" />
            <rect x="48.6" y="37.8" width="13" height="8.8" rx="4.4" />
          </g>
          <path d="M47.4 41.4H48.6" stroke={`url(#${g.metal})`} strokeWidth="1.2" />
          <path d="M34.4 40.4 30.8 42.2" stroke={`url(#${g.metal})`} strokeWidth="1.1" />
          <path d="M61.6 40.4 65.2 42.2" stroke={`url(#${g.metal})`} strokeWidth="1.1" />
          <path d="M36.2 39.6 39.6 45.2" stroke="#FFFFFF" strokeOpacity="0.3" strokeWidth="1.2" strokeLinecap="round" />
          <path d="M50.4 39.6 53.8 45.2" stroke="#FFFFFF" strokeOpacity="0.3" strokeWidth="1.2" strokeLinecap="round" />
        </g>
      )}
      {/* ---- rim light on the right contour ---- */}
      <g clipPath={`url(#${g.headClip})`}>
        <path d="M64.6 26.4c4.6 5.6 5 16.6-.6 24.4" stroke="#FFFFFF" strokeOpacity="0.48" strokeWidth="2.2" fill="none" strokeLinecap="round" />
      </g>
      <path d="M80.5 96c-2.2-9.2-7.4-15.4-14.5-19.4" stroke="#FFFFFF" strokeOpacity="0.16" strokeWidth="1.7" fill="none" strokeLinecap="round" />

      {/* ---- headwear & accessories ---- */}
      {id === 'scholar' && (
        <g>
          <path d="M31.6 32.6C31.6 22 64.4 22 64.4 32.6V34H31.6Z" fill={`url(#${g.cloth})`} />
          <path d="M48 10.5 71 19 48 27.5 25 19Z" fill={`url(#${g.cloth})`} stroke="#FFFFFF" strokeOpacity="0.15" strokeWidth="0.7" />
          <path d="M25 19 48 27.5V29L25 20.5Z" fill="#0B1220" opacity="0.7" />
          <path d="M71 19 48 27.5V29L71 20.5Z" fill="#0B1220" opacity="0.35" />
          <circle cx="48" cy="19" r="2.1" fill={`url(#${g.metal})`} />
          <path d="M67 19.5c3.5 1.6 4.6 6 3.6 10.6" stroke="#F5C542" strokeWidth="1.3" fill="none" strokeLinecap="round" />
          <circle cx="70.4" cy="31.2" r="2.2" fill="#F5C542" />
          <circle cx="69.8" cy="30.6" r="0.7" fill="#FFF8DB" />
        </g>
      )}
      {id === 'engineer' && (
        <g>
          <path d="M27.5 33.5C27.5 17.5 68.5 17.5 68.5 33.5Z" fill={`url(#${g.metal})`} />
          <path d="M47.2 18.5H48.8V33.5H47.2Z" fill="#000000" opacity="0.1" />
          <path d="M31 25.5c4-5.5 10.5-7.5 17-7.5s13 2 17 7.5" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="1.4" fill="none" strokeLinecap="round" />
          <rect x="23" y="31.5" width="50" height="4.6" rx="2.3" fill={`url(#${g.metal})`} />
          <rect x="23.8" y="32.2" width="48.4" height="1.4" rx="0.7" fill="#FFFFFF" opacity="0.5" />
          <rect x="42.5" y="23.5" width="11" height="6" rx="2" fill="#F8FAFC" />
          <rect x="44" y="25" width="8" height="3" rx="1.2" fill="#FEF9C3" />
          <circle cx="48" cy="26.5" r="1.3" fill="#FDE047" />
        </g>
      )}
      {id === 'aviator' && (
        <g>
          <path d="M30.6 35C30.6 18.6 65.4 18.6 65.4 35" stroke="#111827" strokeWidth="2.6" fill="none" strokeLinecap="round" />
          <path d="M31.4 32.6C32.2 22 39.6 17.4 48 17.4s15.8 4.6 16.6 15.2" stroke="#334155" strokeWidth="1.2" fill="none" strokeLinecap="round" />
          <rect x="26.4" y="38.4" width="8.2" height="10.4" rx="3.4" fill="#1E293B" />
          <Mirror><rect x="26.4" y="38.4" width="8.2" height="10.4" rx="3.4" fill="#1E293B" /></Mirror>
          <rect x="27.6" y="40" width="5.8" height="7.2" rx="2.4" fill="#0EA5E9" opacity="0.5" />
          <Mirror><rect x="27.6" y="40" width="5.8" height="7.2" rx="2.4" fill="#0EA5E9" opacity="0.5" /></Mirror>
          <path d="M64.4 48.8c-1.4 2.8-3 4.6-4.8 5.6" stroke="#111827" strokeWidth="1.8" fill="none" strokeLinecap="round" />
          <circle cx="59.4" cy="54.8" r="1.7" fill="#111827" />
          <circle cx="59.4" cy="54.8" r="0.7" fill="#64748B" />
        </g>
      )}
      {id === 'scientist' && (
        <g>
          <path d="M30 27.4c4.4-1.6 31.6-1.6 36 0" stroke="#334155" strokeWidth="2" fill="none" strokeLinecap="round" />
          <circle cx="39.5" cy="28" r="5.3" fill="#DBEAFE" fillOpacity="0.25" stroke={`url(#${g.accent})`} strokeWidth="2.2" />
          <circle cx="56.5" cy="28" r="5.3" fill="#DBEAFE" fillOpacity="0.25" stroke={`url(#${g.accent})`} strokeWidth="2.2" />
          <path d="M44.8 28H51.2" stroke={`url(#${g.accent})`} strokeWidth="2" />
          <path d="M36.4 26.2c1.2-1 2.8-1.2 4-.6" stroke="#FFFFFF" strokeOpacity="0.8" strokeWidth="0.9" fill="none" strokeLinecap="round" />
          <path d="M53.4 26.2c1.2-1 2.8-1.2 4-.6" stroke="#FFFFFF" strokeOpacity="0.8" strokeWidth="0.9" fill="none" strokeLinecap="round" />
        </g>
      )}
      {id === 'explorer' && (
        <g>
          <path d="M21 29.5c2-4.5 52-4.5 54 0-1.5 4.5-52.5 4.5-54 0Z" fill="#6B4F35" />
          <path d="M21 29.5c5-2.6 49-2.6 54 0-4 1.8-50 1.8-54 0Z" fill="#8A6746" opacity="0.75" />
          <path d="M31.5 29c0-11 33-11 33 0Z" fill="#7C5A3C" />
          <path d="M31.5 25.5c4-5.5 29-5.5 33 0" fill="none" stroke="#A98561" strokeWidth="1.2" opacity="0.7" />
          <rect x="31.5" y="26.8" width="33" height="3.4" rx="1.7" fill="#9F1239" />
          <path d="M48 29.8V27.8" stroke="#F5C542" strokeWidth="1" />
        </g>
      )}

      {/* ---- finishing ---- */}
      <rect width="96" height="96" rx="24" fill={`url(#${g.vignette})`} />
      <rect x="0.5" y="0.5" width="95" height="95" rx="23.5" fill="none" stroke="#FFFFFF" strokeOpacity="0.14" />
    </svg>
  );
}
