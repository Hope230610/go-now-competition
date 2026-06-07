import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { EmotionSpaceCard } from '../EmotionSpaceCard';
import { MemoryRouter } from 'react-router-dom';
import { useAppStore } from '../../../store/useAppStore';
import type { ReactNode } from 'react';

const mockCard = {
  space_type: 'quiet_cafe',
  title: '安静咖啡馆',
  emotion_match_reason: '安静的环境适合放松',
  tags: ['安静', '舒适'],
};

const wrapper = ({ children }: { children: ReactNode }) => (
  <MemoryRouter>{children}</MemoryRouter>
);

describe('EmotionSpaceCard', () => {
  it('renders title and reason', () => {
    render(<EmotionSpaceCard card={mockCard} />, { wrapper });
    expect(screen.getByText('安静咖啡馆')).toBeInTheDocument();
    expect(screen.getByText('安静的环境适合放松')).toBeInTheDocument();
  });

  it('renders tags', () => {
    render(<EmotionSpaceCard card={mockCard} />, { wrapper });
    expect(screen.getByText('安静')).toBeInTheDocument();
    expect(screen.getByText('舒适')).toBeInTheDocument();
  });

  it('renders icon for known space type', () => {
    render(<EmotionSpaceCard card={mockCard} />, { wrapper });
    expect(screen.getByText('☕')).toBeInTheDocument();
  });

  it('renders default icon for unknown space type', () => {
    render(
      <EmotionSpaceCard
        card={{ ...mockCard, space_type: 'unknown_type' }}
      />,
      { wrapper }
    );
    expect(screen.getByText('📍')).toBeInTheDocument();
  });

  it('renders collection button when place_id is present', () => {
    useAppStore.getState().setSessionId('session-1');
    render(
      <EmotionSpaceCard
        card={{ ...mockCard, place_id: 42 }}
      />,
      { wrapper }
    );
    expect(screen.getByRole('button', { name: /收藏/i })).toBeInTheDocument();
  });

  it('does not render collection button without place_id', () => {
    render(<EmotionSpaceCard card={mockCard} />, { wrapper });
    expect(screen.queryByRole('button', { name: /收藏/i })).not.toBeInTheDocument();
  });
});
