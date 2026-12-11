import { useEffect, useId, useRef, useState } from 'react';
import { initials } from '../utils/format';
import { IconCheck, IconClose } from './Icons';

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

export interface AvatarPreset {
  id: AvatarId;
  label: string;
}

export const AVATAR_PRESETS: ReadonlyArray<AvatarPreset> = [
  { id: 'initials', label: 'Default' },
  { id: 'scholar', label: 'Scholar' },
  { id: 'engineer', label: 'Engineer' },
  { id: 'officer', label: 'Officer' },
  { id: 'analyst', label: 'Analyst' },
  { id: 'medic', label: 'Medic' },
  { id: 'aviator', label: 'Aviator' },
  { id: 'scientist', label: 'Scientist' },
  { id: 'explorer', label: 'Explorer' },
];

function AvatarIllustration({ id }: { id: Exclude<AvatarId, 'initials'> }) {
  const uid = useId().replace(/:/g, '');
  const bgId = `${uid}-bg`;
  const skinId = `${uid}-skin`;
  const shadeId = `${uid}-shade`;

  const palettes: Record<
    Exclude<AvatarId, 'initials'>,
    { c1: string; c2: string; outfit: string; outfit2: string; hair: string; accent: string }
  > = {
    scholar: { c1: '#4F7CFF', c2: '#1E40AF', outfit: '#1E293B', outfit2: '#334155', hair: '#1E1B4B', accent: '#FBBF24' },
    engineer: { c1: '#14B8A6', c2: '#0F766E', outfit: '#F97316', outfit2: '#C2410C', hair: '#292524', accent: '#FACC15' },
    officer: { c1: '#3B82F6', c2: '#1D4ED8', outfit: '#1E3A8A', outfit2: '#172554', hair: '#18181B', accent: '#FDE047' },
    analyst: { c1: '#F59E0B', c2: '#B45309', outfit: '#334155', outfit2: '#1E293B', hair: '#3F2E26', accent: '#38BDF8' },
    medic: { c1: '#10B981', c2: '#047857', outfit: '#F8FAFC', outfit2: '#E2E8F0', hair: '#1F2937', accent: '#0EA5E9' },
    aviator: { c1: '#0EA5E9', c2: '#0369A1', outfit: '#0F172A', outfit2: '#1E293B', hair: '#27272A', accent: '#38BDF8' },
    scientist: { c1: '#8B5CF6', c2: '#5B21B6', outfit: '#F1F5F9', outfit2: '#CBD5E1', hair: '#312E81', accent: '#A78BFA' },
    explorer: { c1: '#EC4899', c2: '#9D174D', outfit: '#312E81', outfit2: '#1E1B4B', hair: '#18181B', accent: '#F472B6' },
  };
  const p = palettes[id];

  return (
    <svg viewBox="0 0 96 96" className="avatar-svg" aria-hidden="true">
      <defs>
        <radialGradient id={bgId} cx="32%" cy="25%" r="80%">
          <stop offset="0%" stopColor={p.c1} />
          <stop offset="100%" stopColor={p.c2} />
        </radialGradient>
        <radialGradient id={skinId} cx="38%" cy="32%" r="68%">
          <stop offset="0%" stopColor="#FFE1C6" />
          <stop offset="65%" stopColor="#F4BE96" />
          <stop offset="100%" stopColor="#DDA074" />
        </radialGradient>
        <linearGradient id={shadeId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={p.outfit} />
          <stop offset="100%" stopColor={p.outfit2} />
        </linearGradient>
      </defs>

      <rect width="96" height="96" rx="24" fill={`url(#${bgId})`} />
      <ellipse cx="32" cy="20" rx="26" ry="14" fill="#FFFFFF" opacity="0.14" />

      {/* Shoulders / torso with 3D shading */}
      <path
        d="M18 96 C18 72, 31 64, 48 64 C65 64, 78 72, 78 96 Z"
        fill={`url(#${shadeId})`}
      />
      <path
        d="M40 64 L48 75 L56 64 Z"
        fill="#FFFFFF"
        opacity={id === 'medic' || id === 'scientist' ? 0.9 : 0.22}
      />

      {/* Neck */}
      <rect x="42" y="54" width="12" height="14" rx="6" fill="#E3A57A" />

      {/* Ears */}
      <circle cx="29" cy="43" r="4.5" fill="#E8AC82" />
      <circle cx="67" cy="43" r="4.5" fill="#E8AC82" />

      {/* 3D Head */}
      <circle cx="48" cy="41" r="19" fill={`url(#${skinId})`} />
      <ellipse cx="42" cy="32" rx="8" ry="4.5" fill="#FFFFFF" opacity="0.18" />

      {/* Hair */}
      <path
        d="M29 38 C29 22, 67 22, 67 38 C64 30, 56 27, 48 27 C40 27, 32 30, 29 38 Z"
        fill={p.hair}
      />

      {/* Eyes & smile */}
      <circle cx="41.5" cy="41" r="2.2" fill="#1E293B" />
      <circle cx="54.5" cy="41" r="2.2" fill="#1E293B" />
      <circle cx="42.2" cy="40.3" r="0.7" fill="#FFFFFF" />
      <circle cx="55.2" cy="40.3" r="0.7" fill="#FFFFFF" />
      <path
        d="M42.5 48.5 Q48 53 53.5 48.5"
        fill="none"
        stroke="#9A5B3C"
        strokeWidth="2.2"
        strokeLinecap="round"
      />

      {/* Role-specific 3D accessories */}
      {id === 'scholar' && (
        <g>
          <polygon points="48,13 70,22 48,30 26,22" fill="#1E293B" />
          <rect x="36" y="24" width="24" height="5" rx="2" fill="#0F172A" />
          <path d="M66 23 L66 34" stroke={p.accent} strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="66" cy="35" r="2.5" fill={p.accent} />
        </g>
      )}
      {id === 'engineer' && (
        <g>
          <path d="M27 32 C28 18, 68 18, 69 32 Z" fill={p.accent} />
          <rect x="24" y="30" width="48" height="4.5" rx="2.2" fill="#EAB308" />
          <rect x="44" y="20" width="8" height="9" rx="2" fill="#FEF08A" opacity="0.6" />
        </g>
      )}
      {id === 'officer' && (
        <g>
          <path d="M28 31 L68 31 L64 20 L32 20 Z" fill="#0F172A" />
          <rect x="27" y="30" width="42" height="4" rx="2" fill="#1E293B" />
          <circle cx="48" cy="25" r="3.2" fill={p.accent} />
          <rect x="33" y="75" width="9" height="4" rx="1.5" fill={p.accent} />
        </g>
      )}
      {id === 'analyst' && (
        <g>
          <rect x="35" y="36.5" width="11" height="8" rx="3" fill="none" stroke="#1E293B" strokeWidth="2.2" />
          <rect x="50" y="36.5" width="11" height="8" rx="3" fill="none" stroke="#1E293B" strokeWidth="2.2" />
          <line x1="46" y1="40.5" x2="50" y2="40.5" stroke="#1E293B" strokeWidth="2" />
        </g>
      )}
      {id === 'medic' && (
        <g>
          <path d="M35 66 C35 79, 61 79, 61 66" fill="none" stroke={p.accent} strokeWidth="3" strokeLinecap="round" />
          <circle cx="61" cy="74" r="4" fill={p.accent} />
        </g>
      )}
      {id === 'aviator' && (
        <g>
          <path d="M34 37 H46 L44 45 C40 46, 35 44, 34 37 Z" fill="#0F172A" />
          <path d="M50 37 H62 C61 44, 56 46, 52 45 Z" fill="#0F172A" />
          <line x1="46" y1="38.5" x2="50" y2="38.5" stroke="#38BDF8" strokeWidth="2" />
        </g>
      )}
      {id === 'scientist' && (
        <g>
          <circle cx="41.5" cy="40.5" r="6" fill="#FFFFFF" opacity="0.25" stroke={p.accent} strokeWidth="2" />
          <circle cx="54.5" cy="40.5" r="6" fill="#FFFFFF" opacity="0.25" stroke={p.accent} strokeWidth="2" />
          <line x1="47.5" y1="40.5" x2="48.5" y2="40.5" stroke={p.accent} strokeWidth="2" />
        </g>
      )}
      {id === 'explorer' && (
        <g>
          <path d="M25 40 C24 31, 29 29, 30 33 V46 C27 46, 25 44, 25 40 Z" fill={p.accent} />
          <path d="M71 40 C72 31, 67 29, 66 33 V46 C69 46, 71 44, 71 40 Z" fill={p.accent} />
          <path d="M28 32 C30 18, 66 18, 68 32" fill="none" stroke={p.accent} strokeWidth="3" strokeLinecap="round" />
        </g>
      )}
    </svg>
  );
}

interface ProfileAvatarProps {
  name?: string | null;
  avatarId: AvatarId;
  size?: 'md' | 'xl';
}

export function ProfileAvatar({ name, avatarId, size = 'xl' }: ProfileAvatarProps) {
  const cls = `avatar${size === 'xl' ? ' avatar--xl' : ''}${
    avatarId !== 'initials' ? ' avatar--pic' : ''
  }`;
  return (
    <span className={cls} aria-hidden="true">
      {avatarId === 'initials' ? initials(name) : <AvatarIllustration id={avatarId} />}
    </span>
  );
}

interface AvatarPickerModalProps {
  open: boolean;
  name?: string | null;
  currentAvatar: AvatarId;
  onClose: () => void;
  onSave: (avatarId: AvatarId) => void;
}

export function AvatarPickerModal({
  open,
  name,
  currentAvatar,
  onClose,
  onSave,
}: AvatarPickerModalProps) {
  const [selected, setSelected] = useState<AvatarId>(currentAvatar);
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleRef = useRef<HTMLHeadingElement | null>(null);

  useEffect(() => {
    if (open) setSelected(currentAvatar);
  }, [open, currentAvatar]);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open) {
      if (dlg.showModal) {
        if (!dlg.open) dlg.showModal();
      } else {
        dlg.setAttribute('open', '');
      }
      document.body.classList.add('sheet-open');
      titleRef.current?.focus({ preventScroll: true });
    } else {
      if (dlg.open) dlg.close();
      document.body.classList.remove('sheet-open');
    }
    return () => {
      document.body.classList.remove('sheet-open');
    };
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      className={`sheet avatar-sheet${open ? ' is-open' : ''}`}
      aria-labelledby="avatar-sheet-title"
      onClose={onClose}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose();
      }}
    >
      {open && (
        <div className="sheet__inner">
          <div className="sheet__grip" aria-hidden="true" />
          <div className="sheet__top">
            <ProfileAvatar name={name} avatarId={selected} size="md" />
            <div className="sheet__org">
              <strong id="avatar-sheet-title" tabIndex={-1} ref={titleRef}>
                Choose profile picture
              </strong>
              <span>Select the default initial badge or a 3D illustrated avatar</span>
            </div>
            <button
              type="button"
              className="icon-btn"
              aria-label="Close avatar picker"
              onClick={onClose}
            >
              <IconClose />
            </button>
          </div>

          <div className="sheet__scroll">
            <div className="avatar-grid" role="radiogroup" aria-label="Profile pictures">
              {AVATAR_PRESETS.map((preset) => {
                const isSelected = selected === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    role="radio"
                    aria-checked={isSelected}
                    className={`avatar-choice${isSelected ? ' is-on' : ''}`}
                    onClick={() => setSelected(preset.id)}
                  >
                    <span className="avatar-choice__preview">
                      <ProfileAvatar name={name} avatarId={preset.id} size="xl" />
                      {isSelected && (
                        <span className="avatar-choice__tick" aria-hidden="true">
                          <IconCheck />
                        </span>
                      )}
                    </span>
                    <span className="avatar-choice__label">{preset.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="sheet__foot">
            <button type="button" className="btn btn--ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => {
                onSave(selected);
                onClose();
              }}
            >
              Save picture
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
