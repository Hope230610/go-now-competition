import React, { useEffect, useRef, useState } from 'react';
import AMapLoader from '@amap/amap-jsapi-loader';
import { RouteStop } from '../../services/apiService';

const AMAP_KEY = import.meta.env.VITE_AMAP_KEY || '';
const AMAP_SECURITY_CODE = import.meta.env.VITE_AMAP_SECURITY_CODE || '';

interface RouteMapProps {
  stops: RouteStop[];
  className?: string;
  highlightedStopIndex?: number | null;
}

export const RouteMap: React.FC<RouteMapProps> = ({
  stops,
  className,
  highlightedStopIndex,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);
  const AMapRef = useRef<any>(null);
  const markersRef = useRef<any[]>([]);
  const polylineRef = useRef<any>(null);
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    if (!containerRef.current || stops.length === 0 || !AMAP_KEY) return;

    (window as any)._AMapSecurityConfig = { securityJsCode: AMAP_SECURITY_CODE };

    let map: any;

    AMapLoader.load({
      key: AMAP_KEY,
      version: '2.0',
      plugins: [],
    })
      .then((AMap: any) => {
        map = new AMap.Map(containerRef.current, {
          zoom: 14,
          center: [stops[0].longitude, stops[0].latitude],
          mapStyle: 'amap://styles/normal',
          viewMode: '2D',
        });

        AMapRef.current = AMap;
        mapRef.current = map;
        setMapReady(true);
      })
      .catch((error: any) => {
        console.error('AMap load failed in RouteMap:', error);
      });

    return () => {
      map?.destroy();
      mapRef.current = null;
      AMapRef.current = null;
      markersRef.current = [];
      polylineRef.current = null;
      setMapReady(false);
    };
  }, [stops.length > 0 ? stops[0].place_id : 'init']);

  useEffect(() => {
    const map = mapRef.current;
    const AMap = AMapRef.current;
    if (!map || !mapReady || !AMap || stops.length === 0) return;

    markersRef.current.forEach((marker: any) => map.remove(marker));
    markersRef.current = [];

    if (polylineRef.current) {
      map.remove(polylineRef.current);
      polylineRef.current = null;
    }

    stops.forEach((stop, index) => {
      const isHighlighted = highlightedStopIndex === index;
      const marker = new AMap.Marker({
        position: [stop.longitude, stop.latitude],
        content: `<div style="
          background: ${isHighlighted ? '#f59e0b' : '#FF5D3D'};
          color: white;
          width: ${isHighlighted ? '28px' : '24px'};
          height: ${isHighlighted ? '28px' : '24px'};
          border-radius: 50%;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: ${isHighlighted ? '13px' : '12px'};
          font-weight: bold;
          border: 2px solid white;
          box-shadow: 0 8px 18px rgba(15, 23, 42, 0.18);
          transition: all 0.2s;
        ">${index + 1}</div>`,
        title: stop.place_name,
        anchor: 'center',
      });
      map.add(marker);
      markersRef.current.push(marker);
    });

    if (stops.length >= 2) {
      const path = stops.map((stop) => [stop.longitude, stop.latitude]);
      const polyline = new AMap.Polyline({
        path,
        strokeColor: '#FF5D3D',
        strokeWeight: 4,
        strokeOpacity: 0.75,
        lineJoin: 'round',
      });
      map.add(polyline);
      polylineRef.current = polyline;
    }

    map.setFitView(markersRef.current);
  }, [stops, mapReady, highlightedStopIndex]);

  if (!AMAP_KEY) {
    return (
      <div
        className={`flex h-48 w-full items-center justify-center rounded-3xl bg-slate-50 px-6 text-center text-xs leading-relaxed text-slate-400 ${className || ''}`}
      >
        地图预览需要配置高德 JS API Key；路线顺序和步行时间仍可执行。
      </div>
    );
  }

  if (stops.length === 0) return null;

  return (
    <div
      ref={containerRef}
      className={`h-48 w-full overflow-hidden rounded-3xl ${className || ''}`}
    />
  );
};
