import { useEffect, useRef } from 'react';

interface EventHandlers {
  onJobsUpdated: (inserted: number) => void;
  onScanComplete: (inserted: number) => void;
  onScanError: () => void;
}

export function useEventStream(handlers: EventHandlers) {
  const ref = useRef(handlers);
  ref.current = handlers;

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.EventSource === 'undefined') return;

    let es: EventSource | null = null;
    let reconnectTimer: number | null = null;
    let closed = false;

    const connect = () => {
      if (closed || es) return;
      try {
        es = new EventSource('/api/events');
        es.addEventListener('jobs_updated', (ev) => {
          let inserted = 0;
          try {
            const payload = JSON.parse((ev as MessageEvent).data || '{}');
            if (typeof payload.inserted === 'number') inserted = payload.inserted;
          } catch {
            // ignore malformed payload
          }
          ref.current.onJobsUpdated(inserted);
        });
        es.addEventListener('scan_complete', (ev) => {
          let inserted = 0;
          try {
            const payload = JSON.parse((ev as MessageEvent).data || '{}');
            if (typeof payload.inserted === 'number') inserted = payload.inserted;
          } catch {
            // ignore malformed payload
          }
          ref.current.onScanComplete(inserted);
        });
        es.addEventListener('scan_error', () => {
          ref.current.onScanError();
        });
        es.onerror = () => {
          if (es) {
            es.close();
            es = null;
          }
          if (!closed) {
            reconnectTimer = window.setTimeout(connect, 5000);
          }
        };
      } catch {
        // ignore SSE setup errors
      }
    };

    connect();

    return () => {
      closed = true;
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      if (es) es.close();
    };
  }, []);
}
