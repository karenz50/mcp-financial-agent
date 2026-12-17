export function formatValue(value: number | null | undefined, unit: string): string {
  if (value === null || value === undefined) return "n/a";
  if (unit === "%") return `${value.toFixed(1)}%`;
  if (unit === "USD/shares") return `$${value.toFixed(2)}`;
  const abs = Math.abs(value);
  if (abs >= 1e12) return `$${(value / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `$${(value / 1e9).toFixed(1)}B`;
  if (abs >= 1e6) return `$${(value / 1e6).toFixed(1)}M`;
  return `$${value.toLocaleString()}`;
}

export const metricLabel = (metric: string) => metric.replaceAll("_", " ");
