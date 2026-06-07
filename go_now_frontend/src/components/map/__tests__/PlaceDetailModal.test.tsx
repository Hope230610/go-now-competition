import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { PlaceDetailModal } from '../PlaceDetailModal';
import { useAppStore } from '../../../store/useAppStore';
import { MemoryRouter } from 'react-router-dom';
import type { ReactNode } from 'react';

const mockPlace = {
  id: 1,
  public_id: 'place-001',
  name: '静心咖啡',
  address: '上海市浦东新区',
  latitude: 31.23,
  longitude: 121.47,
  place_type: 'cafe',
  avg_stay_minutes: 40,
  city_id: 1,
  distance_km: 0.5,
  emotion_match_score: 0.8,
  ranking_score: 0.85,
  primary_emotion: '安慰',
  emotion_reason: '安静的环境适合放松',
};

const wrapper = ({ children }: { children: ReactNode }) => (
  <MemoryRouter>{children}</MemoryRouter>
);

describe('PlaceDetailModal', () => {
  it('renders place name and address', () => {
    render(<PlaceDetailModal place={mockPlace} onClose={vi.fn()} />, { wrapper });
    expect(screen.getByText('静心咖啡')).toBeInTheDocument();
    expect(screen.getByText('上海市浦东新区')).toBeInTheDocument();
  });

  it('renders emotion reason', () => {
    render(<PlaceDetailModal place={mockPlace} onClose={vi.fn()} />, { wrapper });
    expect(screen.getByText('安静的环境适合放松')).toBeInTheDocument();
  });

  it('renders distance and stay time', () => {
    render(<PlaceDetailModal place={mockPlace} onClose={vi.fn()} />, { wrapper });
    expect(screen.getByText('0.5km')).toBeInTheDocument();
    expect(screen.getByText('约40分钟')).toBeInTheDocument();
  });

  it('calls onClose when close button clicked', () => {
    const onClose = vi.fn();
    render(<PlaceDetailModal place={mockPlace} onClose={onClose} />, { wrapper });
    fireEvent.click(screen.getByText('×'));
    expect(onClose).toHaveBeenCalled();
  });

  it('renders collection button', () => {
    useAppStore.getState().setSessionId('session-1');
    render(<PlaceDetailModal place={mockPlace} onClose={vi.fn()} />, { wrapper });
    expect(screen.getByRole('button', { name: /收藏/i })).toBeInTheDocument();
  });
});
