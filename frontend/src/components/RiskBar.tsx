import { RISK_COLORS, RISK_ORDER } from '../utils';
import './RiskBar.css';

interface Props {
  milesByRisk: Record<string, number>;
  totalMiles: number;
}

export default function RiskBar({ milesByRisk, totalMiles }: Props) {
  if (totalMiles === 0) return null;

  return (
    <div className="risk-bar">
      {RISK_ORDER.map((level) => {
        const miles = milesByRisk[level] || 0;
        const pct = (miles / totalMiles) * 100;
        if (pct < 0.5) return null;
        return (
          <div
            key={level}
            className="risk-segment"
            style={{
              width: `${pct}%`,
              backgroundColor: RISK_COLORS[level],
            }}
            title={`${level}: ${miles.toFixed(1)} mi`}
          />
        );
      })}
    </div>
  );
}
