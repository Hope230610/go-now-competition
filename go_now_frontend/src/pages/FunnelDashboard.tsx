import React, { useState, useEffect } from 'react';
import { getDeviceId } from '../lib/identity';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

interface FunnelData {
  sessions_started: number;
  reactions_submitted: number;
  return_sessions: number;
  reaction_rate: number;
  return_rate: number;
}

export const FunnelDashboard: React.FC = () => {
  const [data, setData] = useState<FunnelData | null>(null);
  const [days, setDays] = useState(7);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const deviceId = getDeviceId();
    fetch(`${API_BASE}/admin/funnel?days=${days}`, {
      headers: deviceId ? { 'X-Device-ID': deviceId } : {},
    })
      .then(r => r.json())
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [days]);

  return (
    <div className="max-w-lg mx-auto py-8 px-4 space-y-6">
      <h1 className="text-2xl font-bold text-slate-800">Retention Funnel</h1>

      <div className="flex gap-2">
        {[7, 14, 30].map(d => (
          <button
            key={d}
            onClick={() => setDays(d)}
            className={`px-3 py-1 rounded-full text-sm font-medium transition-colors ${
              days === d ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-500'
            }`}
          >
            {d}d
          </button>
        ))}
      </div>

      {loading ? (
        <p className="text-slate-400">Loading...</p>
      ) : data ? (
        <div className="space-y-4">
          <FunnelRow label="Sessions Started" value={data.sessions_started} />
          <FunnelRow label="Reactions Submitted" value={data.reactions_submitted} rate={data.reaction_rate} />
          <FunnelRow label="Return Sessions" value={data.return_sessions} rate={data.return_rate} />
        </div>
      ) : (
        <p className="text-slate-400">No data available</p>
      )}
    </div>
  );
};

const FunnelRow: React.FC<{ label: string; value: number; rate?: number }> = ({ label, value, rate }) => (
  <div className="flex items-center justify-between p-4 bg-white rounded-2xl border border-slate-100">
    <span className="text-sm text-slate-600">{label}</span>
    <div className="text-right">
      <span className="text-xl font-bold text-slate-800">{value}</span>
      {rate !== undefined && (
        <span className="ml-2 text-sm text-slate-400">({(rate * 100).toFixed(0)}%)</span>
      )}
    </div>
  </div>
);
