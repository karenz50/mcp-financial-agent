// mirrors the pydantic models in financial_research_agent/agent/report.py and core/models.py

export interface ComparisonRow {
  ticker: string;
  metric: string;
  unit: string;
  values: Record<string, number | null>;
}

export interface Series {
  name: string;
  data: (number | null)[];
}

export interface ChartData {
  title: string;
  chart_type: "line" | "bar";
  metric: string;
  unit: string;
  labels: string[];
  series: Series[];
}

export interface Source {
  title: string;
  url: string;
}

export interface ToolCall {
  name: string;
  input: Record<string, unknown>;
  output: string;
  is_error: boolean;
}

export interface Usage {
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  latency_s: number;
}

export interface ResearchReport {
  summary: string;
  table: ComparisonRow[];
  charts: ChartData[];
  sources: Source[];
  tool_calls: ToolCall[];
  usage: Usage;
}
