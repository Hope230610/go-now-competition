import { useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Layout } from './components/Layout';
import { Home } from './pages/Home';
import { Analysis } from './pages/Analysis';
import { Result } from './pages/Result';
import { Discover } from './pages/Discover';
import { Footprint } from './pages/Footprint';
import { Profile } from './pages/Profile';
import { RouteResult } from './pages/RouteResult';
import { DiscoveryPlaceDetail } from './pages/DiscoveryPlaceDetail';
import { getOrCreateDeviceId, registerDevice } from './lib/identity';
import { getCurrentUserLocation } from './lib/location';
import { useAppStore } from './store/useAppStore';

let initialLocationRequest: ReturnType<typeof getCurrentUserLocation> | null = null;

function requestInitialLocation() {
  initialLocationRequest ??= getCurrentUserLocation();
  return initialLocationRequest;
}

export default function App() {
  const { setUserLocation, setLocationStatus } = useAppStore();

  useEffect(() => {
    const deviceId = getOrCreateDeviceId();
    registerDevice(deviceId, 'web');
  }, []);

  useEffect(() => {
    let cancelled = false;

    const requestLocation = async () => {
      setLocationStatus('requesting');
      const location = await requestInitialLocation();
      if (cancelled) return;
      if (location) {
        setUserLocation(location);
        setLocationStatus('granted');
      } else {
        setUserLocation(null);
        setLocationStatus('denied');
      }
    };

    requestLocation();

    return () => {
      cancelled = true;
    };
  }, [setLocationStatus, setUserLocation]);

  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/analysis" element={<Analysis />} />
          <Route path="/result" element={<Result />} />
          <Route path="/discover" element={<Discover />} />
          <Route path="/discover/place/:placeId" element={<DiscoveryPlaceDetail />} />
          <Route path="/footprint" element={<Footprint />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/routes" element={<RouteResult />} />
        </Routes>
      </Layout>
    </Router>
  );
}
