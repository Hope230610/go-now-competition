export type DiscoveryPlaceSource = 'space_curation' | 'nearby_place';

export interface DiscoveryPlaceTarget {
  placeId: number;
  publicId?: string | null;
  name: string;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  placeType?: string | null;
  avgStayMinutes?: number | null;
  distanceKm?: number | null;
  primaryEmotion?: string | null;
  reason: string;
  emotionRationale?: string | null;
  atmosphereDescription?: string | null;
  tags: string[];
  imageUrl?: string | null;
  matchScore?: number | null;
  source: DiscoveryPlaceSource;
}

export interface DiscoveryPlaceDetailState {
  place: DiscoveryPlaceTarget;
}
