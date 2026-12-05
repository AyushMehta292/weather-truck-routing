import type { ApiResponse } from '../types';
import RouteForm from './RouteForm';
import RouteSummaryCard from './RouteSummaryCard';
import type { FormData } from '../types';
import './Sidebar.css';

interface Props {
  data: ApiResponse | null;
  loading: boolean;
  error: string | null;
  selectedRoute: number;
  onSubmit: (data: FormData) => void;
  onSelectRoute: (index: number) => void;
}

export default function Sidebar({
  data,
  loading,
  error,
  selectedRoute,
  onSubmit,
  onSelectRoute,
}: Props) {
  return (
    <div className="sidebar">
      <div className="sidebar-section">
        <h2>Route Planner</h2>
        <RouteForm onSubmit={onSubmit} loading={loading} />
      </div>

      {error && (
        <div className="error-box">
          {error}
        </div>
      )}

      {data && (
        <>
          {data.alternatives_info.fallback_reason && (
            <div className="info-box">
              {data.alternatives_info.fallback_reason}
            </div>
          )}

          {data.recommendation.has_no_travel_warning && (
            <div className="warning-box">
              All routes have hazardous conditions. Travel not recommended.
            </div>
          )}

          <div className="sidebar-section routes-section">
            <h3>Routes</h3>
            <div className="route-list">
              {data.routes.map((route) => (
                <RouteSummaryCard
                  key={route.index}
                  summary={route.summary}
                  isRecommended={route.index === data.recommendation.recommended_index}
                  isSelected={route.index === selectedRoute}
                  onClick={() => onSelectRoute(route.index)}
                />
              ))}
            </div>

            <div className="recommendation-reasons">
              <strong>Why this route?</strong>
              <ul>
                {data.recommendation.reasons.map((reason, i) => (
                  <li key={i}>{reason}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="sidebar-section heatmap-section">
            <h3>Weather Heatmap</h3>
          </div>
        </>
      )}
    </div>
  );
}
