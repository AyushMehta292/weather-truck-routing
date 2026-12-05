import { useState } from 'react';
import type { FormData } from '../types';
import { getRoundedDeparture } from '../utils';
import './RouteForm.css';

interface Props {
  onSubmit: (data: FormData) => void;
  loading: boolean;
}

export default function RouteForm({ onSubmit, loading }: Props) {
  const [origin, setOrigin] = useState('');
  const [destination, setDestination] = useState('');
  const [departure, setDeparture] = useState(getRoundedDeparture);
  const [loadLb, setLoadLb] = useState(25000);
  const [checkpointInterval, setCheckpointInterval] = useState<10 | 25 | 50>(25);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit({
      origin,
      destination,
      departure,
      load_lb: loadLb,
      checkpoint_interval_miles: checkpointInterval,
    });
  };

  return (
    <form className="route-form" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="origin">Origin</label>
        <input
          id="origin"
          type="text"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
          placeholder="e.g. Chicago, IL"
          required
        />
      </div>

      <div className="form-group">
        <label htmlFor="destination">Destination</label>
        <input
          id="destination"
          type="text"
          value={destination}
          onChange={(e) => setDestination(e.target.value)}
          placeholder="e.g. Denver, CO"
          required
        />
      </div>

      <div className="form-group">
        <label htmlFor="departure">Departure</label>
        <input
          id="departure"
          type="datetime-local"
          value={departure}
          onChange={(e) => setDeparture(e.target.value)}
          required
        />
      </div>

      <div className="form-row">
        <div className="form-group">
          <label htmlFor="load">Load (lb)</label>
          <input
            id="load"
            type="number"
            value={loadLb}
            onChange={(e) => setLoadLb(Number(e.target.value))}
            min={0}
            max={80000}
            step={1}
          />
        </div>

        <div className="form-group">
          <label htmlFor="interval">Checkpoint interval</label>
          <select
            id="interval"
            value={checkpointInterval}
            onChange={(e) => setCheckpointInterval(Number(e.target.value) as 10 | 25 | 50)}
          >
            <option value={10}>10 miles</option>
            <option value={25}>25 miles</option>
            <option value={50}>50 miles</option>
          </select>
        </div>
      </div>

      <button type="submit" disabled={loading}>
        {loading ? 'Calculating...' : 'Calculate Routes'}
      </button>
    </form>
  );
}
