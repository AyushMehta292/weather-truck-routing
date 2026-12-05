export function formatDuration(hours: number): string {
  const h = Math.floor(hours);
  const m = Math.round((hours - h) * 60);
  if (h === 0) return `${m}m`;
  if (m === 0) return `${h}h`;
  return `${h}h ${m}m`;
}

export function formatLocalTime(isoString: string): string {
  const d = new Date(isoString);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function formatLocalDateTime(isoString: string): string {
  const d = new Date(isoString);
  return d.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function getRoundedDeparture(): string {
  const now = new Date();
  const mins = now.getMinutes();
  const roundedMins = Math.ceil(mins / 15) * 15;
  now.setMinutes(roundedMins, 0, 0);
  if (roundedMins >= 60) {
    now.setHours(now.getHours() + 1);
    now.setMinutes(0);
  }
  // format for datetime-local input (YYYY-MM-DDTHH:MM)
  const pad = (n: number) => n.toString().padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

export function toISOWithOffset(localDatetime: string): string {
  const [datePart, timePart] = localDatetime.split('T');
  const d = new Date(localDatetime);
  const offset = -d.getTimezoneOffset();
  const sign = offset >= 0 ? '+' : '-';
  const absOffset = Math.abs(offset);
  const hours = Math.floor(absOffset / 60).toString().padStart(2, '0');
  const mins = (absOffset % 60).toString().padStart(2, '0');
  return `${datePart}T${timePart}:00${sign}${hours}:${mins}`;
}

export const RISK_COLORS: Record<string, string> = {
  Low: '#22c55e',
  Moderate: '#eab308',
  High: '#f97316',
  Severe: '#ef4444',
  NoTravel: '#7c3aed',
};

export const RISK_ORDER = ['Low', 'Moderate', 'High', 'Severe', 'NoTravel'];
