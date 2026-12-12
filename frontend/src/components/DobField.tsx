import { useEffect, useMemo, useState } from 'react';
import { dobBounds } from '../utils/date';
import { IconAlert, IconCalendar } from './Icons';

interface DobFieldProps {
  value: string; // ISO yyyy-mm-dd or ''
  error?: string;
  onChange: (iso: string) => void;
  onClearError?: () => void;
}

function isoToDisplay(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || '').trim());
  return m ? `${m[3]}/${m[2]}/${m[1]}` : '';
}

/** Auto-insert slashes while typing: 05031998 -> 05/03/1998. */
function formatAsTyped(raw: string): string {
  const trimmed = raw.trim();
  const iso = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed);
  if (iso) return `${iso[3]}/${iso[2]}/${iso[1]}`;
  const dmy = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(trimmed);
  if (dmy) {
    return `${dmy[1].padStart(2, '0')}/${dmy[2].padStart(2, '0')}/${dmy[3]}`;
  }
  const digits = raw.replace(/\D/g, '').slice(0, 8);
  return [digits.slice(0, 2), digits.slice(2, 4), digits.slice(4, 8)].filter(Boolean).join('/');
}

function parseDisplay(text: string): { iso: string; invalid: boolean } {
  if (!text) return { iso: '', invalid: false };
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(text);
  if (!m) return { iso: '', invalid: false };
  const day = Number(m[1]);
  const month = Number(m[2]);
  const year = Number(m[3]);
  const dt = new Date(year, month - 1, day);
  const valid =
    year >= 1900 &&
    dt.getFullYear() === year &&
    dt.getMonth() === month - 1 &&
    dt.getDate() === day;
  if (!valid) return { iso: '', invalid: true };
  return { iso: `${m[3]}-${m[2]}-${m[1]}`, invalid: false };
}

/**
 * Mobile-first date of birth field.
 *
 * The visible control is a plain text input with a numeric keypad that accepts
 * DD/MM/YYYY (slashes are inserted automatically), so users can just type. The
 * native calendar is only opened by tapping the calendar icon, which is a
 * transparent native date input layered over the icon.
 */
export function DobField({ value, error, onChange, onClearError }: DobFieldProps) {
  const [text, setText] = useState(() => isoToDisplay(value));
  const [invalid, setInvalid] = useState(false);
  const bounds = useMemo(() => dobBounds(), []);

  useEffect(() => {
    const { iso } = parseDisplay(text);
    if (value !== iso) {
      setText(isoToDisplay(value));
      setInvalid(false);
    }
    // Sync only when the external value changes (calendar pick, edit mode).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  const handleType = (raw: string) => {
    const next = formatAsTyped(raw);
    setText(next);
    const parsed = parseDisplay(next);
    setInvalid(parsed.invalid);
    onChange(parsed.iso);
    onClearError?.();
  };

  const shownError = error || (invalid ? 'That date does not exist. Use DD/MM/YYYY.' : '');

  return (
    <div className="field">
      <label className="field__label" htmlFor="f-dob">
        Date of birth
      </label>
      <div className="dob">
        <input
          id="f-dob"
          className="input dob__text"
          type="text"
          inputMode="numeric"
          autoComplete="bday"
          placeholder="DD/MM/YYYY"
          maxLength={10}
          aria-invalid={Boolean(shownError)}
          value={text}
          onChange={(e) => handleType(e.target.value)}
        />
        <input
          className="dob__native"
          type="date"
          aria-label="Choose date of birth from the calendar"
          min={bounds.min}
          max={bounds.max}
          value={value}
          onChange={(e) => {
            const next = e.target.value;
            onChange(next);
            setInvalid(false);
            onClearError?.();
          }}
        />
        <span className="dob__cal-icon" aria-hidden="true">
          <IconCalendar />
        </span>
      </div>
      <p className="dob__hint">Type the date as DD/MM/YYYY or tap the calendar icon.</p>
      {shownError && (
        <p className="field__error">
          <IconAlert />
          <span>{shownError}</span>
        </p>
      )}
    </div>
  );
}
