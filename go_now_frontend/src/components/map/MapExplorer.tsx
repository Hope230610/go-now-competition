import React, { useEffect, useRef, useState, useCallback } from 'react';
import AMapLoader from '@amap/amap-jsapi-loader';
import { PlaceDetailModal } from './PlaceDetailModal';
import { EmotionLegend } from './EmotionLegend';
import { createPlaceMarkerElement } from './PlaceMarker';
import { NearbyPlace } from '../../services/apiService';

const AMAP_KEY = import.meta.env.VITE_AMAP_KEY || '';
const AMAP_SECURITY_CODE = import.meta.env.VITE_AMAP_SECURITY_CODE || '';

interface MapExplorerProps {
  places: NearbyPlace[];
  center?: { lat: number; lng: number };
  userLocation?: { lat: number; lng: number } | null;
  selectedPlaceId?: number | null;
  onPlaceSelect?: (place: NearbyPlace) => void;
  onPlaceOpen?: (place: NearbyPlace) => void;
}

export const MapExplorer: React.FC<MapExplorerProps> = ({
  places,
  center = { lat: 31.23, lng: 121.47 },
  userLocation = null,
  selectedPlaceId,
  onPlaceSelect,
  onPlaceOpen,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);
  const AMapRef = useRef<any>(null);
  const markersRef = useRef<any[]>([]);
  const [selectedPlace, setSelectedPlace] = useState<NearbyPlace | null>(null);
  const [mapReady, setMapReady] = useState(false);

  // Initialize map
  useEffect(() => {
    if (!containerRef.current || !AMAP_KEY) return;

    // AMap 2.0 requires security code
    (window as any)._AMapSecurityConfig = { securityJsCode: AMAP_SECURITY_CODE };

    let map: any;

    AMapLoader.load({
      key: AMAP_KEY,
      version: '2.0',
      plugins: ['AMap.ToolBar'],
    })
      .then((AMap) => {
        map = new AMap.Map(containerRef.current, {
          zoom: 13,
          center: [center.lng, center.lat],
          mapStyle: 'amap://styles/light',
          viewMode: '2D',
        });

        map.addControl(new AMap.ToolBar({ position: 'RT' }));
        AMapRef.current = AMap;
        mapRef.current = map;
        setMapReady(true);
      })
      .catch((e: any) => {
        console.error('AMap load failed:', e);
      });

    return () => {
      map?.destroy();
      mapRef.current = null;
      AMapRef.current = null;
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Keep map center in sync with page-level location state.
  useEffect(() => {
    if (!mapReady) return;
    mapRef.current?.setCenter([center.lng, center.lat]);
  }, [center.lat, center.lng, mapReady]);

  // Sync selectedPlaceId from parent
  useEffect(() => {
    if (!selectedPlaceId) {
      setSelectedPlace(null);
      return;
    }
    const place = places.find((p) => p.id === selectedPlaceId);
    if (place) {
      setSelectedPlace(place);
      mapRef.current?.setZoomAndCenter(16, [place.longitude, place.latitude], false);
    }
  }, [selectedPlaceId, places]);

  const handleMarkerClick = useCallback(
    (place: NearbyPlace) => {
      setSelectedPlace(place);
      onPlaceSelect?.(place);
    },
    [onPlaceSelect],
  );

  const handleCloseModal = useCallback(() => {
    setSelectedPlace(null);
  }, []);

  // Render markers
  useEffect(() => {
    const map = mapRef.current;
    const AMap = AMapRef.current;
    if (!map || !mapReady || !AMap) return;

    // Clear old markers
    markersRef.current.forEach((m) => map.remove(m));
    markersRef.current = [];

    // User location marker
    if (userLocation) {
      const userDot = document.createElement('div');
      userDot.className = 'w-4 h-4 bg-blue-500 rounded-full border-2 border-white shadow-lg';
      const userMarker = new AMap.Marker({
        position: [userLocation.lng, userLocation.lat],
        content: userDot,
        anchor: 'center',
      });
      map.add(userMarker);
      markersRef.current.push(userMarker);
    }

    // Place markers
    places.forEach((place) => {
      const el = createPlaceMarkerElement(place, selectedPlace?.id === place.id, () =>
        handleMarkerClick(place),
      );
      const marker = new AMap.Marker({
        position: [place.longitude, place.latitude],
        content: el,
        anchor: 'center',
      });
      map.add(marker);
      markersRef.current.push(marker);
    });
  }, [places, userLocation, selectedPlace, mapReady, handleMarkerClick]);

  if (!AMAP_KEY) {
    return (
      <div className="w-full h-80 bg-slate-100 rounded-3xl flex items-center justify-center text-slate-400 text-sm">
        地图需要高德 JS API Key 配置
      </div>
    );
  }

  return (
    <div data-testid="map-explorer" className="relative w-full h-80 rounded-3xl overflow-hidden">
      <div ref={containerRef} className="w-full h-full" />

      {/* Emotion Legend */}
      <div className="absolute bottom-3 left-3 z-10">
        <EmotionLegend />
      </div>

      {/* Place Detail Modal */}
      {selectedPlace && (
        <PlaceDetailModal
          place={selectedPlace}
          onClose={handleCloseModal}
          onOpenDetail={onPlaceOpen}
        />
      )}
    </div>
  );
};
