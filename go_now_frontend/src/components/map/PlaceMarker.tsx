import React from 'react';
import { NearbyPlace } from '../../services/apiService';

const EMOTION_COLORS: Record<string, string> = {
  '安慰': '#F59E0B',
  '放松': '#22C55E',
  '释放': '#F87171',
  '探索': '#3B82F6',
  '治愈': '#A78BFA',
  '刺激': '#F97316',
  '回忆': '#EC4899',
};

const DEFAULT_COLOR = '#94A3B8';

interface PlaceMarkerProps {
  place: NearbyPlace;
  isSelected?: boolean;
  onClick: () => void;
}

export const PlaceMarker: React.FC<PlaceMarkerProps> = ({
  place,
  isSelected = false,
  onClick,
}) => {
  const color = EMOTION_COLORS[place.primary_emotion || ''] || DEFAULT_COLOR;
  const size = place.emotion_match_score > 0.7 ? 16 : 12;

  return (
    <div
      onClick={onClick}
      className={`rounded-full border-2 border-white shadow-md cursor-pointer transition-transform ${
        isSelected ? 'scale-150 ring-2 ring-blue-400' : 'hover:scale-125'
      }`}
      style={{
        width: size,
        height: size,
        backgroundColor: color,
      }}
    />
  );
};

/** Render a PlaceMarker to a DOM element for use as AMap Marker content. */
export function createPlaceMarkerElement(
  place: NearbyPlace,
  isSelected: boolean,
  onClick: () => void,
): HTMLDivElement {
  const container = document.createElement('div');
  container.style.display = 'inline-block';
  container.dataset.placeId = String(place.id);
  container.dataset.selected = String(isSelected);

  const color = EMOTION_COLORS[place.primary_emotion || ''] || DEFAULT_COLOR;
  const size = place.emotion_match_score > 0.7 ? 16 : 12;

  const dot = document.createElement('div');
  dot.style.width = `${size}px`;
  dot.style.height = `${size}px`;
  dot.style.backgroundColor = color;
  dot.style.borderRadius = '50%';
  dot.style.border = '2px solid white';
  dot.style.boxShadow = '0 1px 3px rgba(0,0,0,0.2)';
  dot.style.cursor = 'pointer';
  dot.style.transition = 'transform 0.15s';

  if (isSelected) {
    dot.style.transform = 'scale(1.5)';
    dot.style.boxShadow = '0 0 0 2px #60A5FA, 0 1px 3px rgba(0,0,0,0.2)';
  }

  dot.addEventListener('click', onClick);
  container.appendChild(dot);

  return container;
}

export { EMOTION_COLORS, DEFAULT_COLOR };
