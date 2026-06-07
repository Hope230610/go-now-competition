import { describe, it, expect, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { DiscoveryPlaceDetail } from '../DiscoveryPlaceDetail';
import * as mapNavigation from '../../lib/mapNavigation';
import { useAppStore } from '../../store/useAppStore';
import type { DiscoveryPlaceDetailState } from '../../types/discovery';
import type { ReactNode } from 'react';

const detailState: DiscoveryPlaceDetailState = {
  place: {
    placeId: 42,
    publicId: 'place-42',
    name: '南头古城',
    address: '深圳市南山区',
    latitude: 22.539,
    longitude: 113.923,
    placeType: 'cultural_exploration',
    avgStayMinutes: 60,
    distanceKm: 4.38,
    primaryEmotion: '探索',
    reason: '探索新鲜空间',
    atmosphereDescription: '街巷密度高，适合慢慢逛。',
    tags: ['探索', '历史街区'],
    matchScore: 0.82,
    source: 'nearby_place',
  },
};

const wrapper = ({ children }: { children: ReactNode }) => (
  <MemoryRouter
    initialEntries={[
      {
        pathname: '/discover/place/42',
        state: detailState,
      },
    ]}
  >
    <Routes>
      <Route path="/discover/place/:placeId" element={children} />
    </Routes>
  </MemoryRouter>
);

describe('DiscoveryPlaceDetail', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useAppStore.setState({
      userLocation: { lat: 22.542, lng: 113.929 },
      sessionId: 'session-1',
    });
  });

  it('renders recommendation reason and route planning for the selected card', () => {
    render(<DiscoveryPlaceDetail />, { wrapper });

    expect(screen.getByRole('heading', { name: '南头古城', level: 2 })).toBeInTheDocument();
    expect(screen.getByText('为什么推荐这里')).toBeInTheDocument();
    expect(screen.getAllByText('探索新鲜空间').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('路径规划')).toBeInTheDocument();
    expect(screen.getByText('打开地图出发')).toBeInTheDocument();
  });

  it('opens map navigation from the primary CTA', () => {
    const openMapNavigation = vi
      .spyOn(mapNavigation, 'openMapNavigation')
      .mockImplementation(() => undefined);
    render(<DiscoveryPlaceDetail />, { wrapper });

    fireEvent.click(screen.getByRole('button', { name: '打开地图出发' }));

    expect(openMapNavigation).toHaveBeenCalledWith({
      latitude: detailState.place.latitude,
      longitude: detailState.place.longitude,
      name: detailState.place.name,
    });
  });
});
