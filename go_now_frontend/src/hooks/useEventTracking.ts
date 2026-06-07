import { useEffect, useRef } from 'react';
import { trackDelivered } from '../services/eventService';

export function useViewTracking(sessionId: string | null) {
  const hasTracked = useRef(false);

  useEffect(() => {
    if (sessionId && !hasTracked.current) {
      const timer = setTimeout(() => {
        trackDelivered(sessionId);
        hasTracked.current = true;
      }, 2000);
      return () => clearTimeout(timer);
    }
  }, [sessionId]);
}
