import React, { useState, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Heart, Share2 } from 'lucide-react';
import type { VisualConfig } from '../lib/emotionVisual';
import { buildFilterString, buildOverlayStyle, getFallbackGradient } from '../lib/emotionVisual';

interface EmotionSpacePortalProps {
  visual: VisualConfig | null | undefined;
  activityType: string;
  realPlaceImageUrl?: string | null;
  onSave?: () => void;
  onShare?: () => void;
}

export const EmotionSpacePortal: React.FC<EmotionSpacePortalProps> = ({
  visual,
  activityType,
  realPlaceImageUrl,
  onSave,
  onShare,
}) => {
  const [imageLoaded, setImageLoaded] = useState(false);
  const [imageError, setImageError] = useState(false);
  const [realImageError, setRealImageError] = useState(false);

  // Derive visual state
  // Use real place image as base when available, fall back to visual on error
  const useRealImage = !!realPlaceImageUrl && !realImageError;
  const hasVisual = visual != null && !visual.use_gradient_fallback;
  const filterString = visual ? buildFilterString(visual) : 'none';
  const gradientString = visual
    ? buildOverlayStyle(visual)
    : getFallbackGradient(activityType).gradient;
  const overlayOpacity = visual?.overlay_opacity ?? 0.2;
  const loadingColor = visual?.overlay_colors?.[0] ?? '#ECEFF1';

  const handleImageLoad = useCallback(() => setImageLoaded(true), []);
  const handleImageError = useCallback(() => {
    if (useRealImage) {
      setRealImageError(true);
    } else {
      setImageError(true);
      setImageLoaded(true);
    }
  }, [useRealImage]);

  // Should show image: has real place image or visual, image hasn't errored
  const showImage = useRealImage || (hasVisual && !imageError);

  return (
    <div className="aspect-square relative overflow-hidden">
      {/* Layer 0: Loading state / solid background */}
      {!imageLoaded && (
        <motion.div
          className="absolute inset-0"
          style={{ backgroundColor: loadingColor }}
          animate={{ opacity: [0.6, 1, 0.6] }}
          transition={{ duration: 2, repeat: Infinity, ease: 'easeInOut' }}
        />
      )}

      {/* Layer 1: Base image with CSS filters */}
      <AnimatePresence mode="wait">
        {showImage && (
          <motion.img
            key={useRealImage ? realPlaceImageUrl : visual?.image_url}
            src={useRealImage ? realPlaceImageUrl! : visual!.image_url}
            alt=""
            className="absolute inset-0 w-full h-full object-cover"
            style={{
              filter: useRealImage ? 'none' : filterString,
              transition: 'filter 400ms ease-out',
            }}
            initial={{ opacity: 0 }}
            animate={{ opacity: imageLoaded ? 1 : 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.3 }}
            onLoad={handleImageLoad}
            onError={handleImageError}
          />
        )}
      </AnimatePresence>

      {/* Layer 2: Gradient overlay */}
      <div
        className="absolute inset-0 pointer-events-none"
        style={{
          background: gradientString,
          opacity: showImage ? overlayOpacity : 0.8,
          transition: 'opacity 400ms ease-out, background 400ms ease-out',
        }}
      />

      {/* Layer 3: Grain texture overlay */}
      {visual && visual.grain_intensity > 0 && (
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)'/%3E%3C/svg%3E")`,
            backgroundBlendMode: 'overlay',
            opacity: visual.grain_intensity,
            mixBlendMode: 'overlay',
          }}
        />
      )}

      {/* Gradient-only fallback: show centered emoji when no image at all */}
      {!showImage && imageLoaded && (
        <div className="absolute inset-0 flex items-center justify-center p-12">
          <div className="text-center space-y-4">
            <div className="w-24 h-24 bg-white/80 rounded-3xl shadow-2xl flex items-center justify-center mx-auto text-4xl">
              {getActivityEmoji(activityType)}
            </div>
          </div>
        </div>
      )}

      {/* Loading state: show emoji when image not yet loaded and not errored */}
      {!showImage && !imageLoaded && (
        <div className="absolute inset-0 flex items-center justify-center p-12">
          <div className="text-center space-y-4">
            <div className="w-24 h-24 bg-white/80 rounded-3xl shadow-2xl flex items-center justify-center mx-auto text-4xl">
              {getActivityEmoji(activityType)}
            </div>
          </div>
        </div>
      )}

      {/* Action buttons — always visible */}
      <div className="absolute top-6 right-6 flex gap-2 z-10">
        <button
          onClick={onSave}
          className="w-10 h-10 bg-white/50 backdrop-blur rounded-full flex items-center justify-center text-slate-800 shadow-sm"
        >
          <Heart size={18} />
        </button>
        <button
          onClick={onShare}
          className="w-10 h-10 bg-white/50 backdrop-blur rounded-full flex items-center justify-center text-slate-800 shadow-sm"
        >
          <Share2 size={18} />
        </button>
      </div>
    </div>
  );
};

function getActivityEmoji(activityType: string): string {
  const type = activityType?.toLowerCase() || '';
  if (type.includes('cafe') || type.includes('coffee')) return '☕';
  if (type.includes('park') || type.includes('nature') || type.includes('garden')) return '🌿';
  if (type.includes('book') || type.includes('library')) return '📚';
  if (type.includes('walk') || type.includes('stroll')) return '🚶';
  if (type.includes('gym') || type.includes('exercise') || type.includes('fitness')) return '💪';
  if (type.includes('museum') || type.includes('gallery')) return '🎨';
  if (type.includes('restaurant') || type.includes('food')) return '🍜';
  if (type.includes('water') || type.includes('lake') || type.includes('river')) return '🌊';
  if (type.includes('cinema') || type.includes('movie')) return '🎬';
  if (type.includes('shopping') || type.includes('mall')) return '🛍️';
  return '🌿';
}
