import { useState, useCallback } from 'react';
import RouteForm from './components/RouteForm';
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

  return (
    <div className="app-container">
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
            <p>Routes loaded: {data.routes.length}</p>
            <p>Selected: Route {selectedRoute + 1}</p>
          </div>
        )}
      </div>
      <div className="map-placeholder">
        <p>Map will be added next</p>
      </div>
    </div>
  );
}
