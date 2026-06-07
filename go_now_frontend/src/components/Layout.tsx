import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { User } from 'lucide-react';

interface Props {
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { path: '/discover', label: '发现' },
  { path: '/', label: '出发' },
  { path: '/footprint', label: '足迹' },
  { path: '/profile', label: '我的' },
];

export const Layout: React.FC<Props> = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col max-w-lg mx-auto bg-white shadow-2xl relative">
      <header className="px-6 pt-10 pb-6 flex justify-between items-center bg-white/50 sticky top-0 z-10 backdrop-blur-sm">
        <div className="flex items-center gap-2">
          <div className="w-10 h-10 bg-brand-primary rounded-2xl rotate-12 flex items-center justify-center shadow-lg shadow-brand-primary/20">
            <span className="text-white font-bold text-xl -rotate-12">快</span>
          </div>
          <h1 className="text-2xl font-display font-extrabold tracking-tight text-slate-800">
            现在就出发
          </h1>
        </div>
        <button
          onClick={() => navigate('/profile')}
          className="w-8 h-8 rounded-full bg-slate-100 flex items-center justify-center hover:bg-slate-200 transition-colors"
        >
          <User size={14} className="text-slate-500" />
        </button>
      </header>

      <main className="flex-1 px-6 pb-24 overflow-y-auto">
        {children}
      </main>

      <footer className="fixed bottom-0 left-0 right-0 max-w-lg mx-auto bg-linear-to-t from-white via-white to-transparent pt-12 pb-6 px-6 pointer-events-none">
        <div className="pointer-events-auto bg-slate-900 text-white rounded-full py-4 px-6 flex justify-between shadow-2xl">
          {NAV_ITEMS.map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <button
                key={item.path}
                onClick={() => navigate(item.path)}
                className={`transition-all ${
                  isActive
                    ? 'text-white font-bold text-[13px] scale-110 -translate-y-0.5'
                    : 'text-white/60 hover:text-white text-[11px]'
                }`}
              >
                <span className={isActive ? 'text-[13px]' : 'text-[11px]'}>{item.label}</span>
              </button>
            );
          })}
        </div>
      </footer>
    </div>
  );
};
