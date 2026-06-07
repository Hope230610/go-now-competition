import { useEffect, useRef, useCallback } from 'react';
import { emitEvent } from '../services/eventService';

/**
 * Tracks behavioral signals on the Result page for experiment analysis.
 *
 * Events emitted:
 * - result_page_viewed: page mount with timestamp and optional first interaction
 * - scroll_back_detected: user scrolled up past the motivation card
 * - text_selection_detected: user selected text in the recommendation area
 *
 * All events are fire-and-forget. Failures are silently caught.
 */
export function useResultPageTracking(sessionId: string | null) {
  const viewTracked = useRef(false);
  const scrollBackTracked = useRef(false);
  const firstInteractionAt = useRef<number | null>(null);
  const motivationCardRef = useRef<HTMLDivElement | null>(null);

  // Track page view on mount
  useEffect(() => {
    if (!sessionId || viewTracked.current) return;

    const viewedAt = new Date().toISOString();
    viewTracked.current = true;

    // Delay slightly to ensure page is rendered
    const timer = setTimeout(() => {
      emitEvent(sessionId, 'result_page_viewed', { viewed_at: viewedAt });
    }, 500);

    return () => clearTimeout(timer);
  }, [sessionId]);

  // Track first interaction (any click/tap on the page)
  const trackFirstInteraction = useCallback(() => {
    if (firstInteractionAt.current !== null) return;
    firstInteractionAt.current = Date.now();

    if (sessionId) {
      emitEvent(sessionId, 'result_page_viewed', {
        first_interaction_at: new Date(firstInteractionAt.current).toISOString(),
      });
    }
  }, [sessionId]);

  // Scroll-back detection: user scrolls up past the motivation card
  useEffect(() => {
    const card = motivationCardRef.current;
    if (!card || !sessionId || scrollBackTracked.current) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        // When motivation card becomes visible again after being scrolled past
        if (entry.isIntersecting && !scrollBackTracked.current) {
          scrollBackTracked.current = true;
          emitEvent(sessionId, 'scroll_back_detected', {
            scroll_back_at: new Date().toISOString(),
          });
        }
      },
      { threshold: 0.5 }
    );

    observer.observe(card);
    return () => observer.disconnect();
  }, [sessionId]);

  // Text selection detection
  useEffect(() => {
    if (!sessionId) return;

    const handleSelection = () => {
      const selection = window.getSelection();
      if (!selection || selection.isCollapsed) return;

      const text = selection.toString().trim();
      if (text.length < 2) return;

      emitEvent(sessionId, 'text_selection_detected', {
        selected_length: text.length,
        selected_at: new Date().toISOString(),
      });
    };

    document.addEventListener('mouseup', handleSelection);
    document.addEventListener('touchend', handleSelection);

    return () => {
      document.removeEventListener('mouseup', handleSelection);
      document.removeEventListener('touchend', handleSelection);
    };
  }, [sessionId]);

  return {
    motivationCardRef,
    trackFirstInteraction,
  };
}
