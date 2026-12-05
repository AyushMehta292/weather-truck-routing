import { useState, useCallback, useRef } from 'react';
import Sidebar from './components/Sidebar';
import RouteMap from './components/RouteMap';
import { fetchRoutes } from './api';
import { toISOWithOffset } from './utils';
import type { ApiResponse, FormData } from './types';

export default function App() {
  const [data, setData] = useState<ApiResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedRoute, setSelectedRoute] = useState(0);
  const [hourOffset, setHourOffset] = useState(0);
  
  const rafRef = useRef<number | null>(null);

  const handleSubmit = useCallback(async (formData: FormData) => {
    setLoading(true);
    setError(null);
    setHourOffset(0);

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

  const handleHourChange = useCallback((hour: number) => {
    // throttle slider updates with requestAnimationFrame for smooth feel
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = requestAnimationFrame(() => {
      setHourOffset(hour);
    });
  }, []);

  return (
    <>
      <Sidebar
        data={data}
        loading={loading}
        error={error}
        selectedRoute={selectedRoute}
        hourOffset={hourOffset}
        onSubmit={handleSubmit}
        onSelectRoute={handleSelectRoute}
        onHourChange={handleHourChange}
      />
      <RouteMap
        data={data}
        selectedRoute={selectedRoute}
        hourOffset={hourOffset}
        onSelectRoute={handleSelectRoute}
      />
    </>
  );
}
