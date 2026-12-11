import type { OptionItem } from '../constants/taxonomy';
import { IconAlert, IconCheck } from './Icons';

interface OptionChipGroupProps {
  legendId: string;
  label: string;
  name: string;
  mode: 'radio' | 'checkbox';
  options: ReadonlyArray<OptionItem>;
  selected: string | string[];
  scrollable?: boolean;
  error?: string;
  onChange: (value: string) => void;
}

export function OptionChipGroup({
  legendId,
  label,
  name,
  mode,
  options,
  selected,
  scrollable = false,
  error,
  onChange,
}: OptionChipGroupProps) {
  const isChecked = (val: string) =>
    Array.isArray(selected) ? selected.includes(val) : selected === val;

  return (
    <div className="field">
      <p className="field__label" id={legendId}>
        {label}
      </p>
      <div
        className={scrollable ? 'chips chips--scroll' : 'chips'}
        role={mode === 'radio' ? 'radiogroup' : 'group'}
        aria-labelledby={legendId}
      >
        {options.map((opt) => (
          <label key={opt.v} className="chip-opt">
            <input
              type={mode}
              name={name}
              value={opt.v}
              checked={isChecked(opt.v)}
              onChange={() => onChange(opt.v)}
            />
            <span className="tick">
              <IconCheck />
            </span>
            <span className="chip-opt__body">
              {opt.l}
              {opt.h && <span className="chip-opt__hint">{opt.h}</span>}
            </span>
          </label>
        ))}
      </div>
      {error && (
        <p className="field__error">
          <IconAlert />
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}

interface ToggleLineProps {
  checked: boolean;
  title: string;
  subtitle: string;
  onChange: (checked: boolean) => void;
}

export function ToggleLine({ checked, title, subtitle, onChange }: ToggleLineProps) {
  return (
    <label className="toggle-line">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="box">
        <IconCheck />
      </span>
      <span className="toggle-line__body">
        {title}
        <small>{subtitle}</small>
      </span>
    </label>
  );
}
