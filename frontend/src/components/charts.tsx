"use client";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ChartPoint } from "@/lib/data";
import { number, time } from "@/lib/data";
import { State } from "./ui";
export function TrendChart({
  points,
  unit = "µg/m³",
  timezone = "Asia/Kolkata",
  comparison = false,
  aggregated = false,
}: {
  points: ChartPoint[];
  unit?: string;
  timezone?: string;
  comparison?: boolean;
  aggregated?: boolean;
}) {
  if (
    !points.some(
      (x) => x.value !== null || x.actual != null || x.predicted != null,
    )
  )
    return (
      <State
        title="No series to plot"
        description="Only real, available samples appear here. Missing values are left as gaps."
      />
    );
  const label = (value: string) => (aggregated ? value : time(value, timezone));
  return (
    <div className="chart-container">
      <div className="chart-unit">
        {unit} · {timezone}
      </div>
      <div
        role="img"
        aria-label={`${comparison ? "Actual versus predicted" : "Concentration trend"} chart with ${points.length} samples. ${unit}. ${timezone}. Missing samples remain gaps.`}
        className="chart"
      >
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={points}
            margin={{ top: 14, right: 12, left: 0, bottom: 10 }}
          >
            <defs>
              <linearGradient id="chartEmerald" x1="0" y1="0" x2="0" y2="1">
                <stop
                  offset="0%"
                  stopColor="var(--chart-green)"
                  stopOpacity={0.24}
                />
                <stop
                  offset="100%"
                  stopColor="var(--chart-green)"
                  stopOpacity={0}
                />
              </linearGradient>
            </defs>
            <CartesianGrid
              stroke="var(--border)"
              vertical={false}
              strokeDasharray="3 6"
            />
            <XAxis
              dataKey="at"
              tickFormatter={label}
              minTickGap={65}
              tick={{ fill: "var(--muted)", fontSize: 10 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              tick={{ fill: "var(--muted)", fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              width={42}
              domain={["auto", "auto"]}
            />
            <Tooltip
              contentStyle={{
                background: "var(--panel)",
                border: "1px solid var(--border)",
                borderRadius: 12,
                color: "var(--text)",
                fontSize: 12,
              }}
              labelFormatter={(v) => label(String(v))}
              formatter={(v, name) => [
                `${number(typeof v === "number" ? v : null, 2)} ${unit}`,
                String(name ?? "Value"),
              ]}
            />
            {comparison ? (
              <>
                <Line
                  type="linear"
                  dataKey="actual"
                  name="Actual target"
                  stroke="var(--chart-green)"
                  dot={false}
                  strokeWidth={2}
                  connectNulls={false}
                  isAnimationActive={false}
                />
                <Line
                  type="linear"
                  dataKey="predicted"
                  name="Model prediction"
                  stroke="var(--chart-cyan)"
                  dot={false}
                  strokeDasharray="5 4"
                  strokeWidth={2}
                  connectNulls={false}
                  isAnimationActive={false}
                />
              </>
            ) : (
              <Area
                type="linear"
                dataKey="value"
                name="Concentration"
                stroke="var(--chart-green)"
                strokeWidth={2}
                fill="url(#chartEmerald)"
                connectNulls={false}
                isAnimationActive={false}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <div className="chart-legend">
        <span>
          <i />
          {comparison ? "Actual target" : "Available samples"}
        </span>
        {comparison && (
          <span>
            <i className="cyan" />
            Model prediction
          </span>
        )}
        <span className="muted">{points.length} samples · gaps preserved</span>
      </div>
    </div>
  );
}
