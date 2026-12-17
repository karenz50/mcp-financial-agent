"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { formatValue } from "@/lib/format";
import type { ChartData } from "@/lib/types";

// validated categorical palette, assigned in fixed order
const SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];

export function ChartCard({ chart }: { chart: ChartData }) {
  const data = chart.labels.map((label, i) => ({
    label,
    ...Object.fromEntries(chart.series.map((s) => [s.name, s.data[i]])),
  }));
  const format = (v: unknown) => formatValue(typeof v === "number" ? v : null, chart.unit);
  const axes = (
    <>
      <CartesianGrid stroke="#ececec" vertical={false} />
      <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: "#d0d0d0" }} tick={{ fill: "#666" }} />
      <YAxis tickFormatter={format} tickLine={false} axisLine={false} tick={{ fill: "#666" }} width={72} />
      <Tooltip formatter={format} />
      {chart.series.length > 1 && <Legend />}
    </>
  );
  const color = (i: number) => SERIES_COLORS[i % SERIES_COLORS.length];

  return (
    <figure className="card chart">
      <figcaption>{chart.title}</figcaption>
      <ResponsiveContainer width="100%" height={280}>
        {chart.chart_type === "bar" ? (
          <BarChart data={data} barGap={2}>
            {axes}
            {chart.series.map((s, i) => (
              <Bar key={s.name} dataKey={s.name} fill={color(i)} radius={[4, 4, 0, 0]} maxBarSize={28} />
            ))}
          </BarChart>
        ) : (
          <LineChart data={data}>
            {axes}
            {chart.series.map((s, i) => (
              <Line key={s.name} dataKey={s.name} stroke={color(i)} strokeWidth={2} dot={{ r: 4 }} connectNulls />
            ))}
          </LineChart>
        )}
      </ResponsiveContainer>
    </figure>
  );
}
