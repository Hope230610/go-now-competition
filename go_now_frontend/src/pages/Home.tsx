import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Phone, Heart } from 'lucide-react';
import { useAppStore } from '../store/useAppStore';
import { analyzeEmotion, submitFeedback, getMemorySummary, MemorySummary, fetchReentrySessions, dismissReentry, ReentrySession } from '../services/apiService';
import { emitBehaviorEvent } from '../services/eventService';
import { trackEmotionSubmit } from '../services/eventService';
import { useNavigate } from 'react-router-dom';
import { FeedbackPrompt } from './FeedbackPrompt';
import { ResumeCard } from '../components/ResumeCard';
import { HeroSection } from '../components/home/HeroSection';
import { EmotionCardGrid } from '../components/home/EmotionCardGrid';
import { InputArea } from '../components/home/InputArea';
import { PrimaryCTA } from '../components/home/PrimaryCTA';
import { SceneRecommendations } from '../components/home/SceneRecommendations';
import { getCurrentUserLocation } from '../lib/location';

interface CrisisResources {
  is_crisis: boolean;
  hotlines: Array<{ name: string; phone: string; description: string }>;
  message: string;
}

export const Home: React.FC = () => {
  const {
    userInput, setUserInput, setIsAnalyzing, setEmotionAnalysis, setRecommendations,
    setSessionId, setRecommendationItemIds, setPendingFeedback, pendingFeedback,
    setContinuationPrompt, actionSession, setActionSession,
    userLocation, setUserLocation, setLocationStatus,
  } = useAppStore();
  const navigate = useNavigate();
  const [memorySummary, setMemorySummary] = useState<MemorySummary | null>(null);
  const [crisisResources, setCrisisResources] = useState<CrisisResources | null>(null);
  const [degraded, setDegraded] = useState(false);
  const [reentrySessions, setReentrySessions] = useState<ReentrySession[]>([]);
  const [locationToast, setLocationToast] = useState<string | null>(null);
  const [selectedEmotion, setSelectedEmotion] = useState<string | null>(null);

  // Load memory summary for ambient display
  useEffect(() => {
    getMemorySummary()
      .then(setMemorySummary)
      .catch(() => {}); // Silent fail — memory is optional
  }, []);

  // Load re-entry sessions on app mount
  useEffect(() => {
    fetchReentrySessions()
      .then((res) => {
        if (res.has_unresolved) {
          setReentrySessions(res.sessions);
        }
      })
      .catch(() => {}); // Silent fail — reentry is optional
  }, []);

  const handleReentryDismiss = async (sessionId: string) => {
    await dismissReentry(sessionId).catch(() => {});
    setReentrySessions((prev) => prev.filter((s) => s.session_id !== sessionId));
  };

  const handleReentryResume = (_sessionId: string, _actionState: string) => {
    navigate('/');
  };

  const handleEmotionSelect = (label: string) => {
    setSelectedEmotion(label);
    setUserInput(label);
  };

  const handleStart = async () => {
    // Fallback: if no text input, use selected emotion
    const input = userInput.trim() || selectedEmotion || '';
    if (!input) return;

    // Track abandonment of previous action session if active
    if (actionSession && (actionSession.action_state === 'NAVIGATING' || actionSession.action_state === 'DEPARTED')) {
      try {
        const currentSessionId = useAppStore.getState().sessionId;
        if (currentSessionId) {
          emitBehaviorEvent(currentSessionId, 'action_abandoned', {
            action_session_id: actionSession.action_session_id,
            old_state: actionSession.action_state,
          });
        }
      } catch {
        // Best-effort
      }
      setActionSession(null);
    }

    // Track emotion submit event
    const currentSessionId = useAppStore.getState().sessionId;
    if (currentSessionId) {
      trackEmotionSubmit(currentSessionId, input.length);
    }

    let location = userLocation;
    if (!location) {
      setLocationStatus('requesting');
      location = await getCurrentUserLocation();
      if (location) {
        setUserLocation(location);
        setLocationStatus('granted');
      } else {
        setLocationStatus('denied');
        setLocationToast('需要开启定位，才能按你现在的位置推荐');
        setTimeout(() => setLocationToast(null), 3000);
        return;
      }
    }

    setIsAnalyzing(true);
    navigate('/analysis');

    try {
      const response = await analyzeEmotion(input, location);
      setSessionId(response.session_id);
      setLocationToast(null);
      handleAnalyzeResponse(response);
    } catch (error) {
      console.error(error);
      navigate('/'); // Return to home on error so user isn't stuck on analysis page
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleAnalyzeResponse = (response: Awaited<ReturnType<typeof analyzeEmotion>>) => {
    // Crisis mode: show hotline screen instead of results
    if (response.runtime_mode === 'crisis_lock' && response.crisis_resources) {
      setCrisisResources(response.crisis_resources);
      setIsAnalyzing(false);
      return;
    }

    setEmotionAnalysis(response.emotion_analysis);
    setRecommendations(response.recommendations);
    setRecommendationItemIds(
      response.recommendations.map(r => r.recommendation_item_id)
    );
    setDegraded(response.degraded ?? false);

    // Retention: store continuation prompt
    if (response.continuation_prompt) {
      setContinuationPrompt(response.continuation_prompt);
    }

    // P2: Check for pending feedback from previous session
    if (response.pending_feedback) {
      setPendingFeedback(response.pending_feedback);
    }
  };

  const handleFeedback = async (wentOut: boolean, satisfaction?: number) => {
    if (!pendingFeedback) return;
    try {
      await submitFeedback(pendingFeedback.session_id, {
        recommendation_item_id: pendingFeedback.recommendation_item_id,
        went_out: wentOut,
        satisfaction,
      });
    } catch {
      // Silent fail
    }
    setPendingFeedback(null);
  };

  return (
    <div className="space-y-8 py-4">
      {/* Location toast */}
      <AnimatePresence>
        {locationToast && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="fixed top-4 left-1/2 -translate-x-1/2 z-50 bg-slate-800 text-white text-sm px-4 py-2 rounded-full shadow-lg"
          >
            {locationToast}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Crisis screen overlay */}
      <AnimatePresence>
        {crisisResources && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="bg-white rounded-3xl p-8 shadow-lg border border-red-100 space-y-6"
          >
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 bg-red-50 rounded-2xl flex items-center justify-center">
                <Heart size={24} className="text-red-500" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-800">我在听</h2>
                <p className="text-sm text-slate-500">你不是一个人</p>
              </div>
            </div>

            <p className="text-slate-600 leading-relaxed">
              {crisisResources.message}
            </p>

            <div className="space-y-3">
              {crisisResources.hotlines.map((hotline, i) => (
                <a
                  key={i}
                  href={`tel:${hotline.phone}`}
                  className="flex items-center gap-4 p-4 bg-slate-50 rounded-2xl hover:bg-red-50 transition-colors group"
                >
                  <div className="w-10 h-10 bg-red-100 rounded-xl flex items-center justify-center group-hover:bg-red-200 transition-colors">
                    <Phone size={18} className="text-red-600" />
                  </div>
                  <div className="flex-1">
                    <p className="font-medium text-slate-800">{hotline.name}</p>
                    <p className="text-xs text-slate-400">{hotline.description}</p>
                  </div>
                  <span className="text-sm font-mono text-red-600 font-medium">
                    {hotline.phone}
                  </span>
                </a>
              ))}
            </div>

            <button
              onClick={() => setCrisisResources(null)}
              className="w-full py-3 text-sm text-slate-400 hover:text-slate-600 transition-colors"
            >
              返回
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* P2: Feedback prompt from previous session */}
      {pendingFeedback && (
        <FeedbackPrompt feedback={pendingFeedback} onSubmit={handleFeedback} />
      )}

      {/* Re-entry sessions from behavioral reconnect */}
      <ResumeCard
        sessions={reentrySessions}
        onResume={handleReentryResume}
        onDismiss={handleReentryDismiss}
      />

      {/* Ambient memory surface */}
      {memorySummary?.last_outing && (
        <p className="text-xs text-slate-400 leading-relaxed">
          你上次出门是{memorySummary.days_since_outing === 0 ? '今天' : `${memorySummary.days_since_outing}天前`}
          {memorySummary.last_outing.location && `，在${memorySummary.last_outing.location}`}
          {memorySummary.last_outing.satisfaction && memorySummary.last_outing.satisfaction >= 4 && '，感觉还不错'}
        </p>
      )}

      <HeroSection />
      <EmotionCardGrid selected={selectedEmotion} onSelect={handleEmotionSelect} />
      <InputArea value={userInput} onChange={setUserInput} />
      <PrimaryCTA onClick={handleStart} />
      <SceneRecommendations />
    </div>
  );
};
