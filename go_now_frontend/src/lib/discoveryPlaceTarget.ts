import type { NearbyPlace, SpaceCurationCard } from '../services/apiService';
import type { DiscoveryPlaceTarget } from '../types/discovery';

export function targetFromNearbyPlace(place: NearbyPlace): DiscoveryPlaceTarget {
  return {
    placeId: place.id,
    publicId: place.public_id,
    name: place.name,
    address: place.address,
    latitude: place.latitude,
    longitude: place.longitude,
    placeType: place.place_type,
    avgStayMinutes: place.avg_stay_minutes,
    distanceKm: place.distance_km,
    primaryEmotion: place.primary_emotion,
    reason: place.emotion_reason || place.atmosphere_description || '这个地方和你现在的状态比较贴近。',
    atmosphereDescription: place.atmosphere_description,
    tags: [place.primary_emotion, place.place_type].filter(Boolean) as string[],
    imageUrl: place.image_url,
    matchScore: place.emotion_match_score,
    source: 'nearby_place',
  };
}

export function targetFromSpaceCard(
  card: SpaceCurationCard,
  nearby?: NearbyPlace,
): DiscoveryPlaceTarget | null {
  if (!card.place_id) return null;

  return {
    placeId: card.place_id,
    publicId: nearby?.public_id,
    name: nearby?.name || card.title,
    address: nearby?.address ?? null,
    latitude: card.coordinates?.lat ?? nearby?.latitude ?? null,
    longitude: card.coordinates?.lng ?? nearby?.longitude ?? null,
    placeType: nearby?.place_type ?? card.space_type,
    avgStayMinutes: nearby?.avg_stay_minutes ?? null,
    distanceKm: nearby?.distance_km ?? null,
    primaryEmotion: nearby?.primary_emotion ?? null,
    reason: card.emotion_rationale || card.emotion_match_reason,
    emotionRationale: card.emotion_rationale,
    atmosphereDescription: card.atmosphere_description ?? nearby?.atmosphere_description ?? null,
    tags: card.tags,
    imageUrl: card.image_url ?? nearby?.image_url ?? null,
    matchScore: card.match_score ?? nearby?.emotion_match_score ?? null,
    source: 'space_curation',
  };
}
