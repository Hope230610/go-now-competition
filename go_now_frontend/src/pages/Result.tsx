import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { useAppStore } from '../store/useAppStore';
import { MapPin, Clock, ArrowRight, Navigation, ChevronDown, ChevronUp, Sparkles, Award, Route } from 'lucide-react';
import { RecommendationItem, createActionSession, updateActionState, submitReflection } from '../services/apiService';
import { EmotionalReasoningCard } from '../components/EmotionalReasoningCard';
import { EmotionSpacePortal } from '../components/EmotionSpacePortal';
import { useNavigate } from 'react-router-dom';
import { trackClicked, trackSaved, trackNavigationOpened, trackDepartureStarted, trackReturnAfterAction, trackArrivalConfirmed, trackRecommendationExpand, trackReflectionOpen, trackReflectionSubmit, trackReflectionSkip, emitBehaviorEvent } from '../services/eventService';
import { submitFeedback } from '../services/apiService';
import { useViewTracking } from '../hooks/useEventTracking';
import { useResultPageTracking } from '../hooks/useResultPageTracking';
import { ReactionBar } from '../components/ReactionBar';
import { openMapNavigation } from '../lib/mapNavigation';

export const Result: React.FC = () => {
  const { recommendations, emotionAnalysis, sessionId, recommendationItemIds, continuationPrompt, actionSession, setActionSession, setSelectedRecommendation } = useAppStore();
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [reactions, setReactions] = useState<Record<number, 'like' | 'neutral' | 'dislike'>>({});
  const [showReasoning, setShowReasoning] = useState(false);
  const [showDeparturePrompt, setShowDeparturePrompt] = useState(false);
  const [showArrivalPrompt, setShowArrivalPrompt] = useState(false);
  const [showReflection, setShowReflection] = useState(false);
  const [reflectionEmotion, setReflectionEmotion] = useState<string | null>(null);
  const [isNavigating, setIsNavigating] = useState(false);
  const navigate = useNavigate();

  // P2: Track delivery when Result page mounts
  useViewTracking(sessionId);

  // Experiment: behavioral tracking (page view, scroll-back, text selection)
  const { motivationCardRef, trackFirstInteraction } = useResultPageTracking(sessionId);

  // Check if we should show departure prompt (returning from map)
  useEffect(() => {
    if (actionSession && actionSession.action_state === 'NAVIGATING') {
      setShowDeparturePrompt(true);
      if (sessionId) {
        trackReturnAfterAction(sessionId, actionSession.action_session_id);
      }
    }
    if (actionSession && actionSession.action_state === 'DEPARTED') {
      setShowArrivalPrompt(true);
    }
  }, []);

  if (!recommendations || recommendations.length === 0) {
    return (
      <div className="h-[60vh] flex flex-col items-center justify-center text-center space-y-6">
        <p className="text-slate-400">没能找到合适的去处，再试试吧？</p>
        <button
          onClick={() => navigate('/')}
          className="px-8 py-3 bg-slate-900 text-white rounded-full font-bold"
        >
          返回首页
        </button>
      </div>
    );
  }

  const selected = recommendations[selectedIndex];
  const selectedItemId = recommendationItemIds[selectedIndex] || '';

  const handleReaction = (reaction: 'like' | 'neutral' | 'dislike') => {
    setReactions(prev => ({ ...prev, [selectedIndex]: reaction }));
    if (sessionId && selectedItemId) {
      const satisfactionMap = { like: 5, neutral: 3, dislike: 1 };
      submitFeedback(sessionId, {
        recommendation_item_id: selectedItemId,
        went_out: reaction !== 'dislike',
        satisfaction: satisfactionMap[reaction],
      }).catch(() => {});
      emitBehaviorEvent(sessionId, 'feedback_tapped', { reaction, recommendation_item_id: selectedItemId });
    }
  };

  const handleDeparture = async () => {
    if (!sessionId || !selectedItemId) return;

    setIsNavigating(true);
    trackFirstInteraction();
    setSelectedRecommendation(selectedIndex);

    // Submit selection feedback with Top-K context
    const selectedRank = selected.rank || selectedIndex + 1;
    const totalOptions = recommendations.length;
    const unselectedIds = recommendations
      .filter((_, idx) => idx !== selectedIndex)
      .map((_, idx) => recommendationItemIds[idx < selectedIndex ? idx : idx + 1] || '')
      .filter(Boolean);

    submitFeedback(sessionId, {
      recommendation_item_id: selectedItemId,
      went_out: true,
      satisfaction: 5,
      selection_context: {
        selected_rank: selectedRank,
        total_options: totalOptions,
        unselected_item_ids: unselectedIds,
        selection_type: 'chosen',
      },
    }).catch(() => {});

    // Navigation priority: coordinates + place_name → map_search_query → location_name
    const navName = selected.place_name || selected.location_name || selected.title;
    const navDest = {
      name: navName,
      latitude: selected.latitude ?? undefined,
      longitude: selected.longitude ?? undefined,
    };

    try {
      // Create action session with real place data
      const actionRes = await createActionSession(sessionId, {
        place_name: navName,
        latitude: selected.latitude ?? undefined,
        longitude: selected.longitude ?? undefined,
        place_id: selected.place_id ? String(selected.place_id) : undefined,
        recommendation_item_id: selectedItemId,
      });
      setActionSession(actionRes);

      // Track events
      trackClicked(sessionId, selectedItemId);
      trackNavigationOpened(sessionId, selectedItemId, actionRes.action_session_id);

      // Open map navigation
      openMapNavigation(navDest);
    } catch {
      // Fallback: still open map even if API fails
      openMapNavigation(navDest);
    } finally {
      setIsNavigating(false);
    }
  };

  const handleDepartureConfirm = async () => {
    if (!actionSession || !sessionId || !selectedItemId) return;

    try {
      const res = await updateActionState(actionSession.action_session_id, 'DEPARTED');
      setActionSession(res);
      trackDepartureStarted(sessionId, selectedItemId, actionSession.action_session_id);
    } catch {
      // Best-effort
    }
    setShowDeparturePrompt(false);
  };

  const handleArrivalConfirm = async () => {
    if (!actionSession || !sessionId) return;
    try {
      const res = await updateActionState(actionSession.action_session_id, 'ARRIVED');
      setActionSession(res);
      trackArrivalConfirmed(sessionId, selectedItemId, actionSession.action_session_id);
    } catch {
      // Best-effort
    }
    setShowArrivalPrompt(false);
    setShowReflection(true);
    if (sessionId) trackReflectionOpen(sessionId);
  };

  const handleReflectionSubmit = async () => {
    if (!actionSession) return;
    if (sessionId && reflectionEmotion) {
      trackReflectionSubmit(sessionId, reflectionEmotion);
    } else if (sessionId) {
      trackReflectionSkip(sessionId);
    }
    try {
      await submitReflection(actionSession.action_session_id, reflectionEmotion || undefined);
    } catch {
      // Best-effort
    }
    setShowReflection(false);
  };

  return (
    <div className="space-y-8 py-4">
      {/* Collapsible emotion summary — above the fold */}
      <details className="group">
        <summary className="flex items-center gap-2 text-brand-primary font-bold text-sm cursor-pointer select-none">
          <span className="bg-brand-soft px-2 py-0.5 rounded">建议方案</span>
          <span>•</span>
          <span>{emotionAnalysis?.primary_emotion}模式</span>
          <ChevronDown size={14} className="ml-auto group-open:rotate-180 transition-transform" />
        </summary>
        <div className="mt-2 p-4 bg-slate-50 rounded-2xl text-sm text-slate-600">
          <p>强度: {emotionAnalysis?.intensity}/10 · 置信度: {Math.round((emotionAnalysis?.confidence || 0) * 100)}%</p>
          {emotionAnalysis?.secondary_emotion && (
            <p className="text-slate-400 mt-1">伴随情绪: {emotionAnalysis.secondary_emotion}</p>
          )}
        </div>
      </details>

      <header className="space-y-2">
        <h2 className="text-3xl font-display font-extrabold text-slate-800 leading-tight">
          给你找到了<br />
          <span className="gradient-text">几个好去处</span>
        </h2>
        {recommendations.length > 1 && (
          <p className="text-sm text-slate-400">还有 {recommendations.length - 1} 个其他选择</p>
        )}
      </header>

      {/* Horizontal Scroll Selector */}
      <div className="flex gap-4 overflow-x-auto pb-4 scrollbar-hide px-1">
        {recommendations.map((rec, idx) => (
          <button
            key={idx}
            onClick={() => {
              setSelectedIndex(idx);
              trackFirstInteraction();
            }}
            className={`relative flex-shrink-0 min-w-[200px] p-6 rounded-3xl transition-all ${
              selectedIndex === idx
                ? 'bg-slate-900 text-white shadow-2xl shadow-slate-900/20'
                : 'bg-slate-50 text-slate-400 hover:bg-slate-100'
            }`}
          >
            {/* Rank badge */}
            {rec.rank === 1 && (
              <span className="absolute -top-2 -right-2 bg-amber-500 text-white text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-0.5 shadow-sm">
                <Award size={10} />
                AI
              </span>
            )}
            <p className="text-xs opacity-60 mb-1">
              {rec.rank ? `#${rec.rank}` : ''} {rec.activity_type}
            </p>
            <p className="font-bold truncate">{rec.title}</p>
          </button>
        ))}
      </div>

      <motion.div
        key={selectedIndex}
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="space-y-6"
      >
        {/* Destination Card */}
        <div className="bg-white rounded-[40px] border border-slate-100 shadow-2xl shadow-slate-200/50 overflow-hidden">
          <EmotionSpacePortal
            visual={selected.visual ?? null}
            activityType={selected.activity_type}
            realPlaceImageUrl={selected.image_url}
            onSave={() => sessionId && trackSaved(sessionId, selectedItemId)}
          />

          <div className="p-8 space-y-4">
            {/* Destination info */}
            <div className="flex justify-between items-start">
              <div className="space-y-1">
                <h3 className="text-2xl font-bold text-slate-900">
                  {selected.place_name || selected.title}
                </h3>
                <div className="flex items-center gap-1 text-slate-400 text-sm">
                  <MapPin size={14} />
                  <span>{selected.place_area || selected.location_name}</span>
                  {selected.distance_km != null && (
                    <span className="text-slate-300">· {selected.distance_km < 1 ? `${Math.round(selected.distance_km * 1000)}m` : `${selected.distance_km.toFixed(1)}km`}</span>
                  )}
                </div>
                {selected.atmosphere_description && (
                  <p className="text-slate-500 text-xs mt-1 leading-relaxed">{selected.atmosphere_description}</p>
                )}
              </div>
              <div className="bg-slate-50 px-3 py-1.5 rounded-2xl flex items-center gap-1.5 text-slate-600 font-medium text-xs">
                <Clock size={14} />
                {selected.estimated_time}
              </div>
            </div>

            {/* Activity type badge + atmosphere tags */}
            <div className="flex items-center gap-2 flex-wrap">
              <span className="bg-brand-soft text-brand-primary px-3 py-1 rounded-full text-xs font-medium">
                {selected.activity_type}
              </span>
              {selected.atmosphere_tags?.slice(0, 3).map((tag) => (
                <span key={tag} className="bg-slate-100 text-slate-500 px-2 py-0.5 rounded-full text-xs">
                  {tag}
                </span>
              ))}
            </div>

            {/* Primary CTA: 出发 → */}
            <button
              onClick={handleDeparture}
              disabled={isNavigating}
              className="w-full bg-slate-900 text-white py-5 rounded-3xl font-black text-lg flex items-center justify-center gap-3 shadow-xl overflow-hidden group disabled:opacity-50"
            >
              <Navigation size={22} className="group-hover:translate-x-1 group-hover:-translate-y-1 transition-transform" />
              {isNavigating ? '正在打开...' : '出发 →'}
              <ArrowRight size={20} />
            </button>

            {/* Secondary CTA: 生成恢复路线 */}
            <button
              onClick={() => navigate('/routes')}
              className="w-full bg-slate-100 text-slate-700 py-4 rounded-3xl font-bold text-sm flex items-center justify-center gap-2 hover:bg-slate-200 transition-colors"
            >
              <Route size={18} />
              生成恢复路线
            </button>

            {/* Expandable reasoning section */}
            <details className="group/reasoning" onToggle={(e) => {
              if ((e.target as HTMLDetailsElement).open && sessionId) {
                trackRecommendationExpand(sessionId);
              }
            }}>
              <summary className="flex items-center gap-2 text-slate-400 text-sm font-medium cursor-pointer select-none hover:text-slate-600 transition-colors">
                <Sparkles size={14} />
                为什么推荐这里
                <ChevronDown size={14} className="ml-auto group-open/reasoning:rotate-180 transition-transform" />
              </summary>
              <div className="mt-4 space-y-4">
                {selected.emotion_rationale && (
                  <div className="p-5 bg-brand-soft rounded-3xl border border-brand-primary/5">
                    <p className="text-brand-primary font-bold text-sm mb-1 uppercase tracking-wider">情绪匹配</p>
                    <p className="text-slate-700 leading-relaxed text-sm">{selected.emotion_rationale}</p>
                  </div>
                )}
                <div className="p-5 bg-slate-50 rounded-3xl">
                  <p className="text-slate-500 font-bold text-sm mb-1 uppercase tracking-wider">AI 推荐理由</p>
                  <p className="text-slate-700 leading-relaxed text-sm">{selected.reason}</p>
                </div>
                {selected.explainability && (
                  <EmotionalReasoningCard explainability={selected.explainability} />
                )}
                <p className="text-slate-500 text-sm leading-relaxed">
                  {selected.description}
                </p>
              </div>
            </details>
          </div>
        </div>

        {/* Soft departure confirmation prompt */}
        <AnimatePresence>
          {showDeparturePrompt && actionSession?.action_state === 'NAVIGATING' && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="bg-white rounded-3xl border border-slate-100 p-6 shadow-lg"
            >
              <p className="text-slate-600 font-medium text-center mb-4">
                已经出发了吗？
              </p>
              <div className="flex gap-3">
                <button
                  onClick={handleDepartureConfirm}
                  className="flex-1 bg-brand-primary text-white py-3 rounded-2xl font-bold text-sm"
                >
                  已经出发了
                </button>
                <button
                  onClick={() => setShowDeparturePrompt(false)}
                  className="flex-1 bg-slate-100 text-slate-500 py-3 rounded-2xl font-bold text-sm"
                >
                  还没有
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Arrival confirmation prompt */}
        <AnimatePresence>
          {showArrivalPrompt && actionSession?.action_state === 'DEPARTED' && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="bg-white rounded-3xl border border-slate-100 p-6 shadow-lg"
            >
              <p className="text-slate-600 font-medium text-center mb-1">
                到了吗？
              </p>
              <p className="text-slate-400 text-sm text-center mb-4">
                告诉我一声就好
              </p>
              <div className="flex gap-3">
                <button
                  onClick={handleArrivalConfirm}
                  className="flex-1 bg-brand-primary text-white py-3 rounded-2xl font-bold text-sm"
                >
                  到了
                </button>
                <button
                  onClick={() => setShowArrivalPrompt(false)}
                  className="flex-1 bg-slate-100 text-slate-500 py-3 rounded-2xl font-bold text-sm"
                >
                  还没到
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Reflection prompt after arrival */}
        <AnimatePresence>
          {showReflection && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="bg-white rounded-3xl border border-slate-100 p-6 shadow-lg space-y-4"
            >
              <p className="text-slate-600 font-medium text-center">
                现在感觉怎么样？
              </p>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { key: 'happy', label: '心情不错', emoji: '😊' },
                  { key: 'neutral', label: '一般般', emoji: '😐' },
                  { key: 'nothing', label: '没什么感觉', emoji: '😶' },
                  { key: 'tired', label: '有点累', emoji: '😮‍💨' },
                ].map((opt) => (
                  <button
                    key={opt.key}
                    onClick={() => setReflectionEmotion(opt.key)}
                    className={`flex items-center gap-2 p-3 rounded-2xl text-sm font-medium transition-colors ${
                      reflectionEmotion === opt.key
                        ? 'bg-brand-soft text-brand-primary border border-brand-primary/20'
                        : 'bg-slate-50 text-slate-500 hover:bg-slate-100'
                    }`}
                  >
                    <span>{opt.emoji}</span>
                    {opt.label}
                  </button>
                ))}
              </div>
              <button
                onClick={handleReflectionSubmit}
                className="w-full bg-slate-800 text-white py-3 rounded-2xl font-bold text-sm"
              >
                {reflectionEmotion ? '提交' : '跳过'}
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Cold-start note */}
        {selected.cold_start_note && (
          <p className="text-center text-xs text-slate-400 italic">{selected.cold_start_note}</p>
        )}

        {/* Reaction Bar — same-session feedback */}
        <ReactionBar
          onReact={handleReaction}
          activeReaction={reactions[selectedIndex] ?? null}
        />
      </motion.div>

      <div className="pb-8 space-y-4">
        {/* Continuation prompt — ambient text for next-session return */}
        {continuationPrompt && (
          <p className="text-center text-sm text-slate-400 italic">
            {continuationPrompt}
          </p>
        )}
        <button
          onClick={() => navigate('/')}
          className="text-slate-400 text-sm font-medium flex items-center justify-center w-full gap-1 hover:text-slate-600 transition-colors"
        >
          还有其他选择
        </button>
      </div>
    </div>
  );
};
