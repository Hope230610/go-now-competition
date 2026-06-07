/**
 * Emotion Visual utilities — CSS filter composition for Emotion Space Portal.
 *
 * Translates VisualConfig fields into CSS filter + gradient strings.
 * Pure functions, no side effects.
 */

export interface VisualConfig {
  image_url: string;
  filter_intensity: number;
  color_temperature: number;
  saturation: number;
  blur_radius: number;
  brightness: number;
  contrast: number;
  overlay_colors: string[];
  overlay_opacity: number;
  grain_intensity: number;
  use_gradient_fallback: boolean;
  overlay_direction: string;
}

/**
 * Build CSS filter string from VisualConfig.
 *
 * Combines: blur, brightness, contrast, saturate, sepia, hue-rotate.
 * color_temperature → sepia + hue-rotate (warm = more sepia + amber shift).
 */
export function buildFilterString(config: VisualConfig): string {
  const parts: string[] = [];

  // Blur
  if (config.blur_radius > 0) {
    parts.push(`blur(${config.blur_radius}px)`);
  }

  // Brightness
  if (config.brightness !== 1.0) {
    parts.push(`brightness(${config.brightness})`);
  }

  // Contrast
  if (config.contrast !== 1.0) {
    parts.push(`contrast(${config.contrast})`);
  }

  // Saturation
  if (config.saturation !== 1.0) {
    parts.push(`saturate(${config.saturation})`);
  }

  // Color temperature → sepia + hue-rotate
  // temperature 0.0 = cool (no sepia), 0.5 = neutral, 1.0 = warm (max sepia)
  const sepiaAmount = Math.max(0, (config.color_temperature - 0.3) * 0.5);
  if (sepiaAmount > 0.01) {
    parts.push(`sepia(${sepiaAmount.toFixed(2)})`);
  }

  // Hue shift: warm → amber (+15deg), cool → blue (-10deg)
  const hueShift = (config.color_temperature - 0.5) * 30;
  if (Math.abs(hueShift) > 0.5) {
    parts.push(`hue-rotate(${hueShift.toFixed(1)}deg)`);
  }

  return parts.length > 0 ? parts.join(' ') : 'none';
}

/**
 * Build CSS linear-gradient string from overlay_colors.
 * 2 colors → 135deg gradient, 3 colors → 135deg gradient.
 */
export function buildGradientString(colors: string[]): string {
  if (colors.length < 2) return 'none';
  const direction = '135deg';
  return `linear-gradient(${direction}, ${colors.join(', ')})`;
}

/**
 * Build overlay background style respecting overlay_direction.
 * "bottom-up": gradient from bottom (color) to 60% (transparent) — image stays visible on top.
 * "full" or default: diagonal 135deg gradient (legacy behavior).
 */
export function buildOverlayStyle(config: VisualConfig): string {
  if (config.overlay_direction === 'bottom-up' && config.overlay_colors.length >= 2) {
    const bottomColor = config.overlay_colors[config.overlay_colors.length - 1];
    return `linear-gradient(to top, ${bottomColor} 0%, transparent 60%)`;
  }
  return buildGradientString(config.overlay_colors);
}

/**
 * Get a fallback gradient for when no visual config is available.
 * Derives colors from activity_type.
 */
export function getFallbackGradient(activityType: string): {
  gradient: string;
  color: string;
} {
  const activityGradients: Record<string, { gradient: string; color: string }> = {
    cafe: { gradient: 'linear-gradient(135deg, #FFF3E0, #FFCC02)', color: '#FFF3E0' },
    park: { gradient: 'linear-gradient(135deg, #E8F5E9, #A5D6A7)', color: '#E8F5E9' },
    nature: { gradient: 'linear-gradient(135deg, #E3F2FD, #81D4FA)', color: '#E3F2FD' },
    bookstore: { gradient: 'linear-gradient(135deg, #F3E5F5, #CE93D8)', color: '#F3E5F5' },
    exercise: { gradient: 'linear-gradient(135deg, #FFF8E1, #FF8A65)', color: '#FFF8E1' },
    waterfront: { gradient: 'linear-gradient(135deg, #E0F7FA, #80DEEA)', color: '#E0F7FA' },
  };

  const key = activityType?.toLowerCase() || '';
  for (const [k, v] of Object.entries(activityGradients)) {
    if (key.includes(k)) return v;
  }

  return { gradient: 'linear-gradient(135deg, #ECEFF1, #B0BEC5)', color: '#ECEFF1' };
}
