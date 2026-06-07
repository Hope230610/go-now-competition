import React from 'react';

interface DataPoint {
  date: string;
  value: number;
}

interface Props {
  data: DataPoint[];
  label: string;
  color?: string;
  height?: number;
  maxY?: number;
  minY?: number;
}

export const MiniLineChart: React.FC<Props> = ({
  data,
  label,
  color = '#FF5D3D',
  height = 80,
  maxY,
  minY,
}) => {
  if (data.length < 2) {
    return (
      <div className="flex items-center justify-center h-20 text-xs text-slate-400">
        需要更多数据来展示趋势
      </div>
    );
  }

  const width = 280;
  const padding = { top: 10, right: 10, bottom: 20, left: 10 };
  const chartW = width - padding.left - padding.right;
  const chartH = height - padding.top - padding.bottom;

  const values = data.map((d) => d.value);
  const minVal = minY ?? Math.min(...values) * 0.9;
  const maxVal = maxY ?? Math.max(...values) * 1.1;
  const range = maxVal - minVal || 1;

  const points = data.map((d, i) => {
    const x = padding.left + (i / (data.length - 1)) * chartW;
    const y = padding.top + chartH - ((d.value - minVal) / range) * chartH;
    return { x, y };
  });

  const linePath = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
  const areaPath = `${linePath} L ${points[points.length - 1].x} ${padding.top + chartH} L ${points[0].x} ${padding.top + chartH} Z`;

  // Moving average (3-point window)
  const maPoints = data.map((_, i) => {
    const window = data.slice(Math.max(0, i - 1), i + 2);
    const avg = window.reduce((sum, d) => sum + d.value, 0) / window.length;
    const x = padding.left + (i / (data.length - 1)) * chartW;
    const y = padding.top + chartH - ((avg - minVal) / range) * chartH;
    return { x, y };
  });
  const maPath = maPoints.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');

  // X-axis labels (first, middle, last)
  const xLabels = [
    { idx: 0, label: formatDateLabel(data[0].date) },
    { idx: Math.floor(data.length / 2), label: formatDateLabel(data[Math.floor(data.length / 2)].date) },
    { idx: data.length - 1, label: formatDateLabel(data[data.length - 1].date) },
  ];

  return (
    <div>
      <p className="text-xs text-slate-400 mb-2">{label}</p>
      <svg width="100%" viewBox={`0 0 ${width} ${height}`} className="overflow-visible">
        {/* Grid lines */}
        {[0, 0.5, 1].map((pct) => {
          const y = padding.top + chartH * (1 - pct);
          return (
            <line
              key={pct}
              x1={padding.left}
              y1={y}
              x2={padding.left + chartW}
              y2={y}
              stroke="#f1f5f9"
              strokeWidth="1"
            />
          );
        })}

        {/* Area fill */}
        <path d={areaPath} fill={color} opacity="0.08" />

        {/* Moving average line */}
        <path d={maPath} fill="none" stroke={color} strokeWidth="1.5" opacity="0.3" strokeDasharray="4 2" />

        {/* Main line */}
        <path d={linePath} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />

        {/* Data points */}
        {points.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r="3" fill="white" stroke={color} strokeWidth="2" />
        ))}

        {/* X-axis labels */}
        {xLabels.map(({ idx, label: lbl }) => (
          <text
            key={idx}
            x={points[idx].x}
            y={height - 2}
            textAnchor="middle"
            className="text-[9px] fill-slate-400"
          >
            {lbl}
          </text>
        ))}
      </svg>
    </div>
  );
};

function formatDateLabel(dateStr: string): string {
  const date = new Date(dateStr);
  return `${date.getMonth() + 1}/${date.getDate()}`;
}
