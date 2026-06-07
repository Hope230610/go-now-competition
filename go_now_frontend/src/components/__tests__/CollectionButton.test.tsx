import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { CollectionButton } from '../CollectionButton';
import { useAppStore } from '../../store/useAppStore';

// Mock the API service
vi.mock('../../services/apiService', () => ({
  createCollection: vi.fn().mockResolvedValue({
    id: 'col-1',
    place_id: 'place-1',
    place_name: 'Test',
    place_type: 'cafe',
    tags: ['quiet'],
    collected_at: '2026-05-22T00:00:00Z',
  }),
  deleteCollection: vi.fn().mockResolvedValue(undefined),
}));

describe('CollectionButton', () => {
  beforeEach(() => {
    useAppStore.getState().setCollections([]);
    useAppStore.getState().setSessionId('session-1');
  });

  it('renders outline bookmark when not collected', () => {
    render(<CollectionButton placeId="place-1" sessionId="session-1" />);
    expect(screen.getByRole('button', { name: /收藏/i })).toBeInTheDocument();
  });

  it('renders filled bookmark when collected', () => {
    useAppStore.getState().addCollection({
      id: 'col-1',
      place_id: 'place-1',
      place_name: 'Test',
      place_type: 'cafe',
      tags: null,
      collected_at: '',
    });
    render(<CollectionButton placeId="place-1" sessionId="session-1" />);
    expect(screen.getByRole('button', { name: /取消收藏/i })).toBeInTheDocument();
  });

  it('toggles collection on click', async () => {
    const { createCollection } = await import('../../services/apiService');
    render(<CollectionButton placeId="place-1" sessionId="session-1" />);

    const button = screen.getByRole('button', { name: /收藏/i });
    fireEvent.click(button);

    await waitFor(() => {
      expect(createCollection).toHaveBeenCalledWith('session-1', 'place-1');
    });
  });

  it('does not render when no sessionId', () => {
    useAppStore.getState().setSessionId(null as any);
    const { container } = render(
      <CollectionButton placeId="place-1" sessionId={null} />
    );
    expect(container.firstChild).toBeNull();
  });
});
