import type { ApiResponse, FormData } from './types';

export async function fetchRoutes(data: FormData): Promise<ApiResponse> {
  const resp = await fetch('/api/routes/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      origin: data.origin,
      destination: data.destination,
      departure: data.departure,
      load_lb: data.load_lb,
      checkpoint_interval_miles: data.checkpoint_interval_miles,
    }),
  });

  const contentType = resp.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    throw new Error(`Server error (${resp.status})`);
  }

  const json = await resp.json();

  if (!resp.ok) {
    throw new Error(json.error || 'Request failed');
  }

  return json;
}
