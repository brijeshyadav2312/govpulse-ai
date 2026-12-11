import { useEffect, useRef, useState, type ReactNode } from 'react';
import { IconCheck, IconChevronDown } from './Icons';

export interface SelectOption<T extends string> {
  value: T;
  label: string;
}

interface CustomSelectProps<T extends string> {
  id?: string;
  ariaLabel: string;
  options: ReadonlyArray<SelectOption<T>>;
  value: T;
  prefixIcon?: ReactNode;
  onChange: (value: T) => void;
}

export function CustomSelect<T extends string>({
  id,
  ariaLabel,
  options,
  value,
  prefixIcon,
  onChange,
}: CustomSelectProps<T>) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const btnRef = useRef<HTMLButtonElement | null>(null);

  const selected = options.find((o) => o.value === value) ?? options[0];

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent | TouchEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        btnRef.current?.focus();
      }
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('touchstart', onPointerDown, { passive: true });
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('touchstart', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  return (
    <div className={`cselect${open ? ' is-open' : ''}`} ref={wrapRef}>
      <button
        ref={btnRef}
        id={id}
        type="button"
        className="cselect__btn"
        aria-label={selected?.label ? `${ariaLabel}: ${selected.label}` : ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {prefixIcon && <span className="cselect__prefix">{prefixIcon}</span>}
        <span className="cselect__label">{selected?.label}</span>
        <IconChevronDown className="cselect__chev" />
      </button>

      {open && (
        <div className="cselect__menu" role="listbox" aria-label={ariaLabel}>
          {options.map((opt) => {
            const isSelected = opt.value === value;
            return (
              <button
                key={opt.value}
                type="button"
                role="option"
                aria-selected={isSelected}
                className={`cselect__opt${isSelected ? ' is-on' : ''}`}
                onClick={() => {
                  onChange(opt.value);
                  setOpen(false);
                }}
              >
                <span>{opt.label}</span>
                {isSelected && <IconCheck />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
