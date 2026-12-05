# Weather-Aware Truck Routing

A web app that helps truck drivers choose the safest route based on weather conditions, load weight, and travel time.

**Live:** https://weather-truck-routing-three.vercel.app

## What it does

- Takes origin, destination, departure time, and load weight
- Fetches up to 3 route alternatives
- Samples weather at checkpoints along each route (10/25/50 mile intervals)
- Classifies risk at each checkpoint using wind, rain, and snow thresholds
- Applies load-based adjustments for high winds
- Recommends the safest route
- Shows all routes, checkpoints, and risk levels on an interactive map
- Includes a 48-hour departure slider with corridor heatmap overlay

## Local setup

### Backend (Django)

```bash
cd weather-truck-routing
pip install -r requirements.txt
python manage.py runserver 8000
```

Health check: `curl http://localhost:8000/api/health/`

### Frontend (Vite + React)

```bash
cd weather-truck-routing/frontend
npm install
npm run dev
```

Opens at http://localhost:5173, proxies /api to Django.

### Running tests

```bash
cd weather-truck-routing
pytest tests/ -v
```

## APIs used

All APIs are keyless and free:

- **Nominatim** (OpenStreetMap): Geocoding place names to coordinates. Rate-limited but sufficient for this use case.
- **OSRM** (project-osrm.org): Routing with alternatives. The public server sometimes returns fewer than 3 alternatives; when this happens, detour routes are generated via midpoint offsets.
- **Open-Meteo**: Weather forecasts. Provides hourly data including wind gusts, rain, showers, and snowfall. Using gusts rather than sustained wind speed because gusts better represent peak danger to trucks.

## Risk classification

| Condition | Low | Moderate | High | Severe | No Travel |
|-----------|-----|----------|------|--------|-----------|
| Wind (mph) | <25 | 25-34 | 35-44 | 45-54 | >=55 |
| Rain (in/hr) | <0.10 | 0.10-0.25 | 0.25-0.50 | 0.50-1.00 | >1.00 |
| Snow (in/hr) | <0.5 | 0.5-1.0 | 1.0-2.0 | 2.0-3.0 | >3.0 |

### Boundary interpretation

- **Wind**: Continuous ranges with lower bound inclusive. 25 mph is Moderate, 35 is High, etc.
- **Rain and Snow**: Bands include the upper edge. 0.25 in/hr rain is Moderate, not High. 0.50 is High, not Severe. Only strictly above 1.00 is No Travel.

### Load rules

Load rules use strict `>` for weight thresholds and can only raise risk, never lower it:

- Wind >=55 mph: No Travel for any load
- Wind 45-54 mph with load >30,000 lb: No Travel
- Wind 35-44 mph with load >40,000 lb: Severe

Exactly 30,000 lb at 50 mph stays Severe. Exactly 40,000 lb at 40 mph stays High.

### Checkpoint risk

Each checkpoint's overall risk is the worst of wind, rain, and snow, with load rules applied on top.

## Weather timing

Weather is fetched for each checkpoint using the forecast hour nearest to: departure time + ETA at that checkpoint. The ETA is computed from OSRM's step-by-step duration data, not a constant speed assumption.

All times are normalized to UTC internally to avoid naive/aware datetime mixing.

## Route recommendation

Routes are ranked by a strict sort key (not weighted):

1. Has any No Travel miles (true ranks last)
2. No Travel miles (fewer is better, when comparing routes that all have NT)
3. Severe miles (fewer is better)
4. High miles (fewer is better)
5. Average risk (lower is better)
6. Duration (shorter is better)

## Miles attribution

Each checkpoint covers half the distance to its neighbors:
- First checkpoint: half the gap to the next checkpoint
- Last checkpoint: half the gap from the previous checkpoint
- Middle checkpoints: half the gap to each neighbor

## Detour fallback

When OSRM returns fewer than 3 alternatives, the app generates detour routes by routing through via-points offset ~20 miles north or south of the route midpoint. These are marked as detours in the UI.

## Caching

Weather responses are cached in memory for 15 minutes. The cache is bounded to 100 entries and clears on restart.

## Design notes

- **React + TypeScript + Vite** for the frontend, deployed as static assets
- **Django (JsonResponse views)** for the backend API, deployed as a serverless function on Vercel
- **MapLibre GL** for map rendering (open-source alternative to Mapbox)
- **Corridor heatmap** shows risk across a wider area, not just along the route line
- Risk colors follow a traffic-light pattern (green/yellow/orange/red/purple)
- Mobile-responsive layout with the sidebar stacking above the map on narrow screens

## Known limitations

- Relies on public APIs which may be rate-limited or occasionally unavailable
- Weather forecast limited to 48 hours ahead
- Checkpoint weather is sampled at intervals, not continuous
- Load rules only consider wind, not how load affects handling in rain/snow
- No account creation or saved routes
- Heatmap slider miles breakdown uses simplified equal-share attribution
