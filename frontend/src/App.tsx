import { useState, useCallback } from 'react';
import RouteForm from './components/RouteForm';
import RouteMap from './components/RouteMap';
import { fetchRoutes } from './api';
import { toISOWithOffset } from './utils';
import type { ApiResponse, FormData } from './types';

export default function App() {
  const [data, setData] = useState<ApiResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedRoute, setSelectedRoute] = useState(0);

  const handleSubmit = useCallback(async (formData: FormData) => {
    setLoading(true);
    setError(null);

    try {
      const result = await fetchRoutes({
        ...formData,
        departure: toISOWithOffset(formData.departure),
      });
      setData(result);
      setSelectedRoute(result.recommendation.recommended_index);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed');
      setData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleSelectRoute = useCallback((index: number) => {
    setSelectedRoute(index);
  }, []);

  return (
    <>
      <div className="sidebar">
        <div className="sidebar-section">
          <h2>Route Planner</h2>
          <RouteForm onSubmit={handleSubmit} loading={loading} />
        </div>

        {error && (
          <div className="error-box">
            {error}
          </div>
        )}

        {data && (
          <div className="sidebar-section">
            <h3>Routes</h3>
            {data.routes.map((route) => (
              <div
                key={route.index}
                className={`route-card-simple ${route.index === selectedRoute ? 'selected' : ''}`}
                onClick={() => handleSelectRoute(route.index)}
              >
                Route {route.index + 1}: {route.summary.distance_miles.toFixed(0)} mi
                {route.index === data.recommendation.recommended_index && ' (recommended)'}
              </div>
            ))}
          </div>
        )}
      </div>
      <RouteMap
        data={data}
        selectedRoute={selectedRoute}
        onSelectRoute={handleSelectRoute}
      />
    </>
  );
}
