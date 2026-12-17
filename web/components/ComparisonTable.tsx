"use client";

import { useMemo, useState } from "react";

import { formatValue, metricLabel } from "@/lib/format";
import type { ComparisonRow } from "@/lib/types";

type SortKey = "ticker" | "metric" | string;

export function ComparisonTable({ rows }: { rows: ComparisonRow[] }) {
  const years = useMemo(() => [...new Set(rows.flatMap((r) => Object.keys(r.values)))].sort(), [rows]);
  const [sort, setSort] = useState<{ key: SortKey; asc: boolean }>({ key: "metric", asc: true });

  const sorted = useMemo(() => {
    const value = (r: ComparisonRow) =>
      sort.key === "ticker" || sort.key === "metric" ? r[sort.key] : (r.values[sort.key] ?? null);
    return [...rows].sort((a, b) => {
      const [x, y] = [value(a), value(b)];
      if (x === null) return 1;
      if (y === null) return -1;
      const cmp = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
      return sort.asc ? cmp : -cmp;
    });
  }, [rows, sort]);

  const header = (key: SortKey, label: string) => (
    <th onClick={() => setSort((s) => ({ key, asc: s.key === key ? !s.asc : true }))}>
      {label} {sort.key === key ? (sort.asc ? "▲" : "▼") : ""}
    </th>
  );

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {header("ticker", "Company")}
            {header("metric", "Metric")}
            {years.map((y) => header(y, `FY${y}`))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={`${r.ticker}-${r.metric}`}>
              <td>{r.ticker}</td>
              <td>{metricLabel(r.metric)}</td>
              {years.map((y) => (
                <td key={y} className="num">
                  {y in r.values ? formatValue(r.values[y], r.unit) : ""}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
