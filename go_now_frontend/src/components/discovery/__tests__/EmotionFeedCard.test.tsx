import { describe, it, expect, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { EmotionFeedCard } from '../EmotionFeedCard';
import * as mapNavigation from '../../../lib/mapNavigation';

const mockPlace = {
  id: 7,
  public_id: 'place-7',
  name: '南头古城',
  address: '深圳市南山区',
  latitude: 22.539,
  longitude: 113.923,
  place_type: 'cultural_exploration',
  avg_stay_minutes: 60,
  city_id: 1,
  distance_km: 4.38,
  emotion_match_score: 0.82,
  ranking_score: 0.9,
  primary_emotion: '探索',
  emotion_reason: '探索新鲜空间',
};

describe('EmotionFeedCard', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('opens place detail when the card is clicked', () => {
    const onOpen = vi.fn();
    render(<EmotionFeedCard place={mockPlace} onOpen={onOpen} />);

    fireEvent.click(screen.getByText('南头古城'));

    expect(onOpen).toHaveBeenCalledWith(mockPlace);
  });

  it('opens map navigation without opening detail when the CTA is clicked', () => {
    const onOpen = vi.fn();
    const openMapNavigation = vi
      .spyOn(mapNavigation, 'openMapNavigation')
      .mockImplementation(() => undefined);
    render(<EmotionFeedCard place={mockPlace} onOpen={onOpen} />);

    fireEvent.click(screen.getByRole('button', { name: '出发' }));

    expect(openMapNavigation).toHaveBeenCalledWith({
      latitude: mockPlace.latitude,
      longitude: mockPlace.longitude,
      name: mockPlace.name,
    });
    expect(onOpen).not.toHaveBeenCalled();
  });
});
