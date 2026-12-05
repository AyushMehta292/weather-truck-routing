import { useMemo } from 'react';
import type { ApiResponse } from '../types';
import { RISK_COLORS } from '../utils';
import './HeatmapPanel.css';

interface Props {
  data: ApiResponse;
  hourOffset: number;
  onHourChange: (hour: number) => void;
}

const RISK_NAMES = ['Low', 'Moderate', 'High', 'Severe', 'NoTravel'];

function getShiftedDeparture(departure: string, hourOffset: number): string {
  const d = new Date(departure);
  d.setHours(d.getHours() + hourOffset);
  return d.toLocaleString([], {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function HeatmapPanel({ data, hourOffset, onHourChange }: Props) {
  // compute worst risk per route per hour
  const routeHourGrid = useMemo(() => {
    return data.routes.map((route) => {
      const hourlyWorst: number[] = [];
      for (let h = 0; h < 48; h++) {
        let worst = 0;
        for (const cpRisks of route.heatmap_grid) {
          if (cpRisks[h] > worst) worst = cpRisks[h];
        }
        hourlyWorst.push(worst);
      }
      return hourlyWorst;
    });
  }, [data.routes]);

  const shiftedDeparture = getShiftedDeparture(data.departure, hourOffset);

  return (
    <div className="heatmap-panel">
      <div className="slider-section">
        <label htmlFor="hour-slider">Departure shift: +{hourOffset}h</label>
        <input
          id="hour-slider"
          type="range"
          min={0}
          max={47}
          value={hourOffset}
          onChange={(e) => onHourChange(Number(e.target.value))}
        />
        <div className="shifted-time">{shiftedDeparture}</div>
      </div>

      <div className="grid-section">
        <div className="grid-header">
          <span className="route-label-header"></span>
          {[0, 6, 12, 18, 24, 30, 36, 42].map((h) => (
            <span key={h} className="hour-mark">+{h}h</span>
          ))}
        </div>
        {data.routes.map((route, ri) => (
          <div key={route.index} className="grid-row">
            <span className="route-label">R{route.index + 1}</span>
            <div className="cells">
              {routeHourGrid[ri].map((risk, h) => (
                <div
                  key={h}
                  className={`cell ${h === hourOffset ? 'selected' : ''}`}
                  style={{ backgroundColor: RISK_COLORS[RISK_NAMES[risk]] }}
                  title={`Route ${route.index + 1}, +${h}h: ${RISK_NAMES[risk]}`}
                  onClick={() => onHourChange(h)}
                />
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="legend">
        {RISK_NAMES.map((name) => (
          <span key={name} className="legend-item">
            <span className="legend-color" style={{ backgroundColor: RISK_COLORS[name] }} />
            {name}
          </span>
        ))}
      </div>
    </div>
  );
}
