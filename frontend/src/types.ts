export interface Coords {
  lat: number;
  lon: number;
}

export interface Weather {
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
}

export interface Risk {
  wind_risk: number;
  rain_risk: number;
  snow_risk: number;
  overall_risk: number;
  risk_name: string;
}

export interface Checkpoint {
  lat: number;
  lon: number;
  distance_miles: number;
  eta: string;
  weather: Weather;
  risk: Risk;
}

export interface RouteSummary {
  route_index: number;
  distance_miles: number;
  duration_hours: number;
  is_detour: boolean;
  detour_direction: string | null;
  miles_by_risk: Record<string, number>;
  avg_risk: number;
  worst_risk: string;
  risk_reasons: Array<{
    mile: number;
    level: string;
    wind_mph: number;
    rain_in_hr: number;
    snow_in_hr: number;
  }>;
}

export interface Route {
  index: number;
  summary: RouteSummary;
  checkpoints: Checkpoint[];
  geometry: [number, number][];
  heatmap_grid: number[][];
}

export interface AlternativesInfo {
  osrm_alternatives: number;
  total_routes: number;
  fallback_routes: number;
  fallback_reason: string | null;
}

export interface Recommendation {
  recommended_index: number;
  has_no_travel_warning: boolean;
  reasons: string[];
  all_summaries: RouteSummary[];
}

export interface HeatmapPoint {
  lat: number;
  lon: number;
  hourly: Array<{
    hour: number;
    time: string;
    wind_mph: number;
    rain_in_hr: number;
    snow_in_hr: number;
  }>;
}

export interface CorridorPoint {
  lat: number;
  lon: number;
  risk: (number | null)[];
}

export interface Corridor {
  points: CorridorPoint[];
  bounds: {
    min_lat: number;
    max_lat: number;
    min_lon: number;
    max_lon: number;
  } | null;
}

export interface ApiResponse {
  origin: { text: string; coords: [number, number] };
  destination: { text: string; coords: [number, number] };
  departure: string;
  load_lb: number;
  checkpoint_interval_miles: number;
  routes: Route[];
  alternatives_info: AlternativesInfo;
  recommendation: Recommendation;
  corridor: Corridor;
}

export interface FormData {
  origin: string;
  destination: string;
  departure: string;
  load_lb: number;
  checkpoint_interval_miles: 10 | 25 | 50;
}
