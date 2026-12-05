import { useMemo } from 'react';
import type { RouteSummary } from '../types';
import { formatDuration, RISK_COLORS, RISK_ORDER } from '../utils';
import RiskBar from './RiskBar';
import './RouteSummaryCard.css';

interface Props {
  summary: RouteSummary;
  heatmapGrid?: (number | null)[][];
  hourOffset: number;
  isRecommended: boolean;
  isSelected: boolean;
  onClick: () => void;
}

const RISK_NAMES = ['Low', 'Moderate', 'High', 'Severe', 'NoTravel'];

export default function RouteSummaryCard({
  summary,
  heatmapGrid,
  hourOffset,
  isRecommended,
  isSelected,
  onClick,
}: Props) {
  const shiftedStats = useMemo(() => {
    if (hourOffset === 0 || !heatmapGrid) return null;
    
    const milesByRisk: Record<string, number> = {};
    RISK_ORDER.forEach((r) => (milesByRisk[r] = 0));
    let noDataMiles = 0;
    
    let worstRisk = 0;
    let hasValidData = false;
    const totalCheckpoints = heatmapGrid.length;
    const milesPerCheckpoint = summary.distance_miles / Math.max(1, totalCheckpoints - 1);
    
    for (let i = 0; i < heatmapGrid.length; i++) {
      const riskLevel = heatmapGrid[i][hourOffset];
      
      let segmentMiles = milesPerCheckpoint;
      if (i === 0 || i === totalCheckpoints - 1) segmentMiles /= 2;
      
      if (riskLevel === null || riskLevel === undefined) {
        noDataMiles += segmentMiles;
      } else {
        hasValidData = true;
        const riskName = RISK_NAMES[riskLevel];
        if (riskLevel > worstRisk) worstRisk = riskLevel;
        milesByRisk[riskName] = (milesByRisk[riskName] || 0) + segmentMiles;
      }
    }
    
    return {
      milesByRisk,
      noDataMiles,
      worstRisk: hasValidData ? RISK_NAMES[worstRisk] : 'Unknown',
    };
  }, [heatmapGrid, hourOffset, summary.distance_miles]);

  const displayStats = shiftedStats || {
    milesByRisk: summary.miles_by_risk,
    noDataMiles: 0,
    worstRisk: summary.worst_risk,
  };

  const hasNoTravel = displayStats.milesByRisk.NoTravel > 0;

  return (
    <div
      className={`route-card ${isSelected ? 'selected' : ''} ${isRecommended ? 'recommended' : ''}`}
      onClick={onClick}
    >
      <div className="route-header">
        <span className="route-label">
          Route {summary.route_index + 1}
          {summary.is_detour && <span className="detour-badge">detour</span>}
        </span>
        {isRecommended && hourOffset === 0 && <span className="rec-badge">Recommended</span>}
        {hasNoTravel && <span className="no-travel-badge">No Travel</span>}
      </div>

      <div className="route-stats">
        <div className="stat">
          <span className="stat-value">{summary.distance_miles.toFixed(0)}</span>
          <span className="stat-label">miles</span>
        </div>
        <div className="stat">
          <span className="stat-value">{formatDuration(summary.duration_hours)}</span>
          <span className="stat-label">duration</span>
        </div>
        <div className="stat">
          <span
            className="stat-value"
            style={{ color: displayStats.worstRisk === 'Unknown' ? '#9ca3af' : RISK_COLORS[displayStats.worstRisk] }}
          >
            {displayStats.worstRisk}
          </span>
          <span className="stat-label">worst</span>
        </div>
      </div>

      <RiskBar milesByRisk={displayStats.milesByRisk} totalMiles={summary.distance_miles} />

      <div className="risk-breakdown">
        {Object.entries(displayStats.milesByRisk)
          .filter(([_, miles]) => miles > 0)
          .map(([level, miles]) => (
            <span key={level} className="risk-item" style={{ color: RISK_COLORS[level] }}>
              {level}: {miles.toFixed(0)} mi
            </span>
          ))}
        {displayStats.noDataMiles > 0 && (
          <span className="risk-item" style={{ color: '#9ca3af' }}>
            No data: {displayStats.noDataMiles.toFixed(0)} mi
          </span>
        )}
      </div>
    </div>
  );
}
