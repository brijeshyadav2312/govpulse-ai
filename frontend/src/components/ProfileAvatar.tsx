import { useEffect, useRef, useState } from 'react';
import { initials } from '../utils/format';
import { AvatarArt, type AvatarId } from './AvatarArt';
import { IconCheck, IconClose } from './Icons';

export type { AvatarId } from './AvatarArt';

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
      {avatarId === 'initials' ? initials(name) : <AvatarArt id={avatarId} />}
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
              <span>Pick the default badge or a detailed 3D-style avatar</span>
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
