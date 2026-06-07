import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Footprint } from '../Footprint';
import { server } from '../../test/handlers';
import { http, HttpResponse } from 'msw';
import type { ReactNode } from 'react';

const API_BASE = 'http://localhost:8000/api/v1';

const wrapper = ({ children }: { children: ReactNode }) => (
  <MemoryRouter>{children}</MemoryRouter>
);

describe('Footprint page', () => {
  beforeEach(() => {
    // Reset to default handlers
    server.resetHandlers();
  });

  it('renders empty state when no timeline and no collections', async () => {
    render(<Footprint />, { wrapper });

    await waitFor(() => {
      expect(screen.getByText('足迹')).toBeInTheDocument();
    });

    // Text is split by <br />, so check for partial match
    expect(screen.getByText(/你还没有出行记录/)).toBeInTheDocument();
    expect(screen.getByText(/下次试试出门走走/)).toBeInTheDocument();
  });

  it('renders collection section when collections exist', async () => {
    server.use(
      http.get(`${API_BASE}/user/collections`, () => {
        return HttpResponse.json({
          collections: [
            {
              id: 'col-1',
              place_id: 'place-1',
              place_name: '静心咖啡',
              place_type: 'cafe',
              tags: ['安静'],
              collected_at: '2026-05-22T00:00:00Z',
            },
          ],
          total: 1,
        });
      })
    );

    render(<Footprint />, { wrapper });

    await waitFor(() => {
      expect(screen.getByText('收藏地点')).toBeInTheDocument();
    });

    expect(screen.getByText('静心咖啡')).toBeInTheDocument();
  });

  it('hides collection section when no collections', async () => {
    render(<Footprint />, { wrapper });

    await waitFor(() => {
      expect(screen.getByText('足迹')).toBeInTheDocument();
    });

    expect(screen.queryByText('收藏地点')).not.toBeInTheDocument();
  });

  it('renders timeline entries when available', async () => {
    server.use(
      http.get(`${API_BASE}/user/memory/timeline`, () => {
        return HttpResponse.json({
          entries: [
            {
              date: '2026-05-20',
              location: '滨江公园',
              emotion_before: '疲劳',
              satisfaction: 4,
              mood_after: 'better',
            },
          ],
          page: 1,
          limit: 20,
          has_more: false,
        });
      })
    );

    render(<Footprint />, { wrapper });

    await waitFor(() => {
      expect(screen.getByText('滨江公园')).toBeInTheDocument();
    });
  });
});
