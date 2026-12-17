import ReactMarkdown from "react-markdown";

import type { ResearchReport } from "@/lib/types";

import { ChartCard } from "./ChartCard";
import { ComparisonTable } from "./ComparisonTable";

export function ResultsView({ report }: { report: ResearchReport }) {
  const { usage } = report;
  return (
    <section className="results">
      <article className="card summary">
        <ReactMarkdown>{report.summary}</ReactMarkdown>
        <p className="meta">
          {usage.model} · {usage.latency_s}s · ${usage.cost_usd.toFixed(4)} · {usage.input_tokens.toLocaleString()} in /{" "}
          {usage.output_tokens.toLocaleString()} out tokens
        </p>
      </article>

      {report.table.length > 0 && <ComparisonTable rows={report.table} />}

      {report.charts.length > 0 && (
        <div className="charts">
          {report.charts.map((c, i) => (
            <ChartCard key={`${c.metric}-${i}`} chart={c} />
          ))}
        </div>
      )}

      <details className="card">
        <summary>Sources ({report.sources.length})</summary>
        <ul>
          {report.sources.map((s) => (
            <li key={s.url}>
              <a href={s.url} target="_blank" rel="noreferrer">
                {s.title}
              </a>
            </li>
          ))}
        </ul>
      </details>

      <details className="card">
        <summary>Agent steps ({report.tool_calls.length})</summary>
        <ol>
          {report.tool_calls.map((t, i) => (
            <li key={i}>
              <code className={t.is_error ? "error" : ""}>{t.name}</code> <code>{JSON.stringify(t.input)}</code>
              {t.is_error && <span className="error"> {t.output}</span>}
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}
