import type { MouseEvent } from 'react';
import { IconBookmark } from './Icons';

interface SaveButtonProps {
  isSaved: boolean;
  postTitle: string;
  size?: 'sm' | 'lg';
  onClick: (e: MouseEvent<HTMLButtonElement>) => void;
}

export function SaveButton({ isSaved, postTitle, size = 'sm', onClick }: SaveButtonProps) {
  return (
    <button
      type="button"
      className={`savebtn${isSaved ? ' is-on' : ''}${size === 'lg' ? ' savebtn--lg' : ''}`}
      aria-pressed={isSaved}
      aria-label={`${isSaved ? 'Remove from saved: ' : 'Save this notice: '}${postTitle}`}
      onClick={onClick}
    >
      <IconBookmark />
    </button>
  );
}
