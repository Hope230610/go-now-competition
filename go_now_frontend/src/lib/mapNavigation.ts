/**
 * Map navigation utility — opens native map apps via platform deeplinks.
 * Falls back to Google Maps web when native apps are unavailable.
 */

export interface MapDestination {
  name?: string;
  latitude?: number;
  longitude?: number;
}

function isIOS(): boolean {
  return /iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
}

function isAndroid(): boolean {
  return /Android/.test(navigator.userAgent);
}

function buildGoogleMapsQuery(dest: MapDestination): string {
  if (dest.latitude != null && dest.longitude != null) {
    return `${dest.latitude},${dest.longitude}`;
  }
  return dest.name || '';
}

function buildGoogleMapsUrl(dest: MapDestination): string {
  const query = encodeURIComponent(buildGoogleMapsQuery(dest));
  return `https://maps.google.com/?q=${query}`;
}

/**
 * Open native map app for navigation to the destination.
 * Tries platform-native maps first, falls back to Google Maps web.
 */
export function openMapNavigation(dest: MapDestination): void {
  const query = buildGoogleMapsQuery(dest);

  if (isIOS()) {
    // Try Apple Maps first
    const appleUrl = `applemaps://?q=${encodeURIComponent(query)}&dirflg=d`;
    window.location.href = appleUrl;
    // No reliable way to detect if Apple Maps opened;
    // web fallback is not needed on iOS since Apple Maps is always available
    return;
  }

  if (isAndroid()) {
    // Try Google Maps app first
    const googleAppUrl = `comgooglemaps://?q=${encodeURIComponent(query)}&directionsmode=walking`;
    const webUrl = buildGoogleMapsUrl(dest);

    // Attempt native app, fall back to web
    const iframe = document.createElement('iframe');
    iframe.style.display = 'none';
    iframe.src = googleAppUrl;
    document.body.appendChild(iframe);

    setTimeout(() => {
      document.body.removeChild(iframe);
      // If the app opened, this line won't execute (page navigated away)
      // If it didn't, open web fallback
      window.open(webUrl, '_blank');
    }, 2000);
    return;
  }

  // Desktop / other: open Google Maps web in new tab
  window.open(buildGoogleMapsUrl(dest), '_blank');
}
