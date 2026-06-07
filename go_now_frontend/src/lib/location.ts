export interface UserLocation {
  lat: number;
  lng: number;
}

export async function getCurrentUserLocation(
  options: PositionOptions = {
    enableHighAccuracy: false,
    timeout: 6000,
    maximumAge: 300000,
  }
): Promise<UserLocation | null> {
  if (typeof navigator === 'undefined' || !('geolocation' in navigator)) {
    return null;
  }

  try {
    const position = await new Promise<GeolocationPosition>((resolve, reject) => {
      navigator.geolocation.getCurrentPosition(resolve, reject, options);
    });
    return {
      lat: position.coords.latitude,
      lng: position.coords.longitude,
    };
  } catch {
    return null;
  }
}
