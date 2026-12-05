import type { RouteSummary } from '../types';
import { formatDuration, RISK_COLORS } from '../utils';
import RiskBar from './RiskBar';
import './RouteSummaryCard.css';

interface Props {
  summary: RouteSummary;
  isRecommended: boolean;
  isSelected: boolean;
  onClick: () => void;
}

export default function RouteSummaryCard({ summary, isRecommended, isSelected, onClick }: Props) {
  const hasNoTravel = summary.miles_by_risk.NoTravel > 0;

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
        {isRecommended && <span className="rec-badge">Recommended</span>}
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
          <span className="stat-value" style={{ color: RISK_COLORS[summary.worst_risk] }}>
            {summary.worst_risk}
          </span>
          <span className="stat-label">worst</span>
        </div>
      </div>

      <RiskBar milesByRisk={summary.miles_by_risk} totalMiles={summary.distance_miles} />

      <div className="risk-breakdown">
        {Object.entries(summary.miles_by_risk)
          .filter(([_, miles]) => miles > 0)
          .map(([level, miles]) => (
            <span key={level} className="risk-item" style={{ color: RISK_COLORS[level] }}>
              {level}: {miles.toFixed(0)} mi
            </span>
          ))}
      </div>
    </div>
  );
}
