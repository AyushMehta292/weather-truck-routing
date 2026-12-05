import { useEffect, useRef, useMemo, useState } from 'react';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import type { FeatureCollection, Point } from 'geojson';
import type { ApiResponse, Checkpoint } from '../types';
import { RISK_COLORS, formatLocalTime } from '../utils';
import './RouteMap.css';

interface Props {
  data: ApiResponse | null;
  selectedRoute: number;
  hourOffset: number;
  onSelectRoute: (index: number) => void;
}

const RISK_NAMES = ['Low', 'Moderate', 'High', 'Severe', 'NoTravel'];

function getRiskFactor(checkpoint: Checkpoint): string {
  const { weather, risk } = checkpoint;
  const factors: string[] = [];

  if (risk.wind_risk === risk.overall_risk && risk.wind_risk > 0) {
    factors.push(`Wind: ${weather.wind_mph.toFixed(1)} mph`);
  }
  if (risk.rain_risk === risk.overall_risk && risk.rain_risk > 0) {
    factors.push(`Rain: ${weather.rain_in_hr.toFixed(2)} in/hr`);
  }
  if (risk.snow_risk === risk.overall_risk && risk.snow_risk > 0) {
    factors.push(`Snow: ${weather.snow_in_hr.toFixed(2)} in/hr`);
  }

  if (factors.length === 0 && risk.overall_risk === 0) {
    return 'All conditions low';
  }

  return factors.join(', ') || `Overall: ${risk.risk_name}`;
}

export default function RouteMap({ data, selectedRoute, hourOffset, onSelectRoute }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const [mapLoaded, setMapLoaded] = useState(false);

  const routeFeatures = useMemo(() => {
    if (!data) return null;

    return data.routes.map((route) => ({
      type: 'Feature' as const,
      properties: {
        index: route.index,
        isSelected: route.index === selectedRoute,
        isRecommended: route.index === data.recommendation.recommended_index,
      },
      geometry: {
        type: 'LineString' as const,
        coordinates: route.geometry.map(([lat, lon]) => [lon, lat]),
      },
    }));
  }, [data, selectedRoute]);

  const checkpointFeatures = useMemo(() => {
    if (!data) return null;

    const route = data.routes.find((r) => r.index === selectedRoute);
    if (!route) return null;

    return route.checkpoints.map((cp, i) => {
      const rawRisk = route.heatmap_grid?.[i]?.[hourOffset];
      const riskLevel = rawRisk ?? cp.risk.overall_risk;
      const riskName = rawRisk === null ? 'NoData' : (RISK_NAMES[riskLevel] || 'Low');
      const shiftedRiskName = rawRisk !== null && rawRisk !== undefined
        ? (RISK_NAMES[rawRisk] || 'Low')
        : null;
      
      return {
        type: 'Feature' as const,
        properties: {
          id: `${selectedRoute}-${i}`,
          riskName,
          riskLevel,
          eta: cp.eta,
          distance: cp.distance_miles,
          wind: cp.weather.wind_mph,
          rain: cp.weather.rain_in_hr,
          snow: cp.weather.snow_in_hr,
          hourOffset,
          riskFactor: hourOffset === 0
            ? getRiskFactor(cp)
            : (shiftedRiskName ? `Risk at +${hourOffset}h: ${shiftedRiskName}` : 'No forecast data'),
        },
        geometry: {
          type: 'Point' as const,
          coordinates: [cp.lon, cp.lat],
        },
      };
    });
  }, [data, selectedRoute, hourOffset]);

  const corridorFeatures = useMemo(() => {
    if (!data?.corridor?.points) return null;
    
    return data.corridor.points.map((point, i) => {
      const riskLevel = point.risk[hourOffset];
      const riskName = riskLevel !== null ? (RISK_NAMES[riskLevel] || 'Low') : null;
      
      return {
        type: 'Feature' as const,
        properties: {
          id: `corridor-${i}`,
          riskLevel,
          riskName,
        },
        geometry: {
          type: 'Point' as const,
          coordinates: [point.lon, point.lat],
        },
      };
    }).filter(f => f.properties.riskLevel !== null);
  }, [data, hourOffset]);

  useEffect(() => {
    const popup = popupRef.current;
    if (popup) {
      popup.remove();
    }
  }, [selectedRoute, hourOffset]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          osm: {
            type: 'raster',
            tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
            tileSize: 256,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
          },
        },
        layers: [{ id: 'osm', type: 'raster', source: 'osm' }],
      },
      center: [-98, 39],
      zoom: 4,
    });

    map.addControl(new maplibregl.NavigationControl(), 'top-right');

    const popup = new maplibregl.Popup({
      closeButton: false,
      closeOnClick: false,
    });
    popupRef.current = popup;

    map.on('mouseenter', 'checkpoints', (e) => {
      if (!e.features || !e.features[0]) return;
      map.getCanvas().style.cursor = 'pointer';
      
      const f = e.features[0];
      const geom = f.geometry as Point;
      const coords: [number, number] = [geom.coordinates[0], geom.coordinates[1]];
      const props = f.properties!;
      const offset = Number(props.hourOffset) || 0;

      let html: string;
      if (props.riskName === 'NoData') {
        html = `
          <div class="checkpoint-popup">
            <div class="popup-header" style="color: #9ca3af">No Data</div>
            <div><strong>ETA:</strong> ${formatLocalTime(props.eta)}</div>
            <div><strong>Mile:</strong> ${Number(props.distance).toFixed(1)}</div>
            <div class="popup-factor">No forecast available for +${offset}h</div>
          </div>
        `;
      } else if (offset > 0) {
        html = `
          <div class="checkpoint-popup">
            <div class="popup-header" style="color: ${RISK_COLORS[props.riskName] || '#888'}">${props.riskName}</div>
            <div><strong>ETA:</strong> ${formatLocalTime(props.eta)}</div>
            <div><strong>Mile:</strong> ${Number(props.distance).toFixed(1)}</div>
            <div class="popup-factor">${props.riskFactor}</div>
          </div>
        `;
      } else {
        html = `
          <div class="checkpoint-popup">
            <div class="popup-header" style="color: ${RISK_COLORS[props.riskName] || '#888'}">${props.riskName}</div>
            <div><strong>ETA:</strong> ${formatLocalTime(props.eta)}</div>
            <div><strong>Mile:</strong> ${Number(props.distance).toFixed(1)}</div>
            <div><strong>Wind:</strong> ${Number(props.wind).toFixed(1)} mph</div>
            <div><strong>Rain:</strong> ${Number(props.rain).toFixed(2)} in/hr</div>
            <div><strong>Snow:</strong> ${Number(props.snow).toFixed(2)} in/hr</div>
            <div class="popup-factor">${props.riskFactor}</div>
          </div>
        `;
      }

      popup.setLngLat(coords).setHTML(html).addTo(map);
    });

    map.on('mouseleave', 'checkpoints', () => {
      map.getCanvas().style.cursor = '';
      popup.remove();
    });

    map.on('load', () => {
      setMapLoaded(true);
    });

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    resizeObserver.observe(containerRef.current);

    mapRef.current = map;

    return () => {
      resizeObserver.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !routeFeatures) return;

    ['routes-bg', 'routes-line', 'routes-selected'].forEach((id) => {
      if (map.getLayer(id)) map.removeLayer(id);
    });
    if (map.getSource('routes')) map.removeSource('routes');

    const geojson: FeatureCollection = {
      type: 'FeatureCollection',
      features: routeFeatures,
    };

    map.addSource('routes', { type: 'geojson', data: geojson });

    map.addLayer({
      id: 'routes-bg',
      type: 'line',
      source: 'routes',
      layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: {
        'line-color': '#64748b',
        'line-width': 8,
        'line-opacity': 0.4,
      },
      filter: ['!=', ['get', 'isSelected'], true],
    });

    map.addLayer({
      id: 'routes-line',
      type: 'line',
      source: 'routes',
      layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: {
        'line-color': [
          'case',
          ['get', 'isRecommended'],
          '#22c55e',
          '#6366f1',
        ],
        'line-width': 5,
        'line-opacity': 0.7,
      },
      filter: ['!=', ['get', 'isSelected'], true],
    });

    map.addLayer({
      id: 'routes-selected',
      type: 'line',
      source: 'routes',
      layout: { 'line-join': 'round', 'line-cap': 'round' },
      paint: {
        'line-color': [
          'case',
          ['get', 'isRecommended'],
          '#16a34a',
          '#2563eb',
        ],
        'line-width': 7,
      },
      filter: ['==', ['get', 'isSelected'], true],
    });
  }, [mapLoaded, routeFeatures]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    const handleRouteClick = (e: maplibregl.MapMouseEvent & { features?: maplibregl.MapGeoJSONFeature[] }) => {
      if (e.features && e.features[0]) {
        const idx = e.features[0].properties?.index;
        if (typeof idx === 'number') onSelectRoute(idx);
      }
    };

    map.on('click', 'routes-bg', handleRouteClick);
    map.on('click', 'routes-line', handleRouteClick);

    return () => {
      map.off('click', 'routes-bg', handleRouteClick);
      map.off('click', 'routes-line', handleRouteClick);
    };
  }, [mapLoaded, onSelectRoute]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    const source = map.getSource('corridor') as maplibregl.GeoJSONSource | undefined;
    
    if (!corridorFeatures || corridorFeatures.length === 0) {
      if (map.getLayer('corridor')) map.removeLayer('corridor');
      if (source) map.removeSource('corridor');
      return;
    }

    const geojson: FeatureCollection = {
      type: 'FeatureCollection',
      features: corridorFeatures,
    };

    if (source) {
      source.setData(geojson);
      return;
    }

    map.addSource('corridor', { type: 'geojson', data: geojson });

    map.addLayer({
      id: 'corridor',
      type: 'circle',
      source: 'corridor',
      paint: {
        'circle-radius': 25,
        'circle-blur': 0.8,
        'circle-opacity': 0.6,
        'circle-color': [
          'match',
          ['get', 'riskName'],
          'Low', RISK_COLORS.Low,
          'Moderate', RISK_COLORS.Moderate,
          'High', RISK_COLORS.High,
          'Severe', RISK_COLORS.Severe,
          'NoTravel', RISK_COLORS.NoTravel,
          'transparent',
        ],
      },
    }, 'routes-bg');
  }, [mapLoaded, corridorFeatures]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    const source = map.getSource('checkpoints') as maplibregl.GeoJSONSource | undefined;
    
    if (!checkpointFeatures) {
      if (map.getLayer('checkpoints')) map.removeLayer('checkpoints');
      if (source) map.removeSource('checkpoints');
      return;
    }

    const geojson: FeatureCollection = {
      type: 'FeatureCollection',
      features: checkpointFeatures,
    };

    if (source) {
      source.setData(geojson);
      return;
    }

    map.addSource('checkpoints', { type: 'geojson', data: geojson });

    map.addLayer({
      id: 'checkpoints',
      type: 'circle',
      source: 'checkpoints',
      paint: {
        'circle-radius': 8,
        'circle-color': [
          'match',
          ['get', 'riskName'],
          'Low', RISK_COLORS.Low,
          'Moderate', RISK_COLORS.Moderate,
          'High', RISK_COLORS.High,
          'Severe', RISK_COLORS.Severe,
          'NoTravel', RISK_COLORS.NoTravel,
          'NoData', '#9ca3af',
          '#888',
        ],
        'circle-stroke-width': 2,
        'circle-stroke-color': '#fff',
      },
    });
  }, [mapLoaded, checkpointFeatures]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !data) return;

    const allCoords: [number, number][] = [];
    data.routes.forEach((route) => {
      route.geometry.forEach(([lat, lon]) => {
        allCoords.push([lon, lat]);
      });
    });

    if (allCoords.length === 0) return;

    const bounds = allCoords.reduce(
      (b, coord) => b.extend(coord),
      new maplibregl.LngLatBounds(allCoords[0], allCoords[0])
    );

    map.fitBounds(bounds, { padding: 60, maxZoom: 9 });
  }, [mapLoaded, data]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded || !data) return;

    const route = data.routes.find((r) => r.index === selectedRoute);
    if (!route) return;

    const coords: [number, number][] = route.geometry.map(([lat, lon]) => [lon, lat]);
    if (coords.length === 0) return;

    const bounds = coords.reduce(
      (b, coord) => b.extend(coord),
      new maplibregl.LngLatBounds(coords[0], coords[0])
    );

    map.fitBounds(bounds, { padding: 60, maxZoom: 9 });
  }, [mapLoaded, selectedRoute, data]);

  return <div ref={containerRef} className="route-map" />;
}
