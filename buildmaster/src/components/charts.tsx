"use client";
import type { ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

// categorical slots in fixed order (validated reference palette)
export const SERIES = ["#257de0", "#f47230", "#00b894"];
const AXIS = { fontSize: 11, fill: "#64748b" };
const GRID = "#e2e8f0";
const tooltipStyle = { borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12, boxShadow: "0 4px 12px rgba(15,23,42,.08)" };
const compact = (v: number) => (Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : Math.abs(v) >= 1e3 ? `${(v / 1e3).toFixed(0)}K` : String(Math.round(v)));

export function ChartBox({ children, height = 260 }: { children: ReactNode; height?: number }) {
  return <div style={{ height }} dir="ltr"><ResponsiveContainer width="100%" height="100%">{children as React.ReactElement}</ResponsiveContainer></div>;
}

export function Bars<T extends object>({ data, x, series, fmt = compact, layout = "horizontal", height }: {
  data: T[]; x: keyof T & string; series: { key: keyof T & string; name: string }[]; fmt?: (v: number) => string; layout?: "horizontal" | "vertical"; height?: number;
}) {
  const vertical = layout === "vertical";
  return (
    <ChartBox height={height}>
      <BarChart data={data} layout={layout} margin={{ top: 8, right: 12, left: vertical ? 8 : 0, bottom: 0 }} barGap={2} barCategoryGap="24%">
        <CartesianGrid stroke={GRID} vertical={vertical} horizontal={!vertical} />
        {vertical ? <XAxis type="number" tick={AXIS} tickFormatter={fmt} axisLine={false} tickLine={false} /> : <XAxis dataKey={x} tick={AXIS} axisLine={{ stroke: GRID }} tickLine={false} />}
        {vertical ? <YAxis type="category" dataKey={x} tick={AXIS} width={130} axisLine={false} tickLine={false} /> : <YAxis tick={AXIS} tickFormatter={fmt} width={64} axisLine={false} tickLine={false} />}
        <Tooltip contentStyle={tooltipStyle} formatter={(v: number) => fmt(v)} cursor={{ fill: "rgba(148,163,184,.12)" }} />
        {series.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />}
        {series.map((s, i) => <Bar key={s.key} dataKey={s.key} name={s.name} fill={SERIES[i]} radius={vertical ? [0, 4, 4, 0] : [4, 4, 0, 0]} maxBarSize={vertical ? 18 : 28} />)}
      </BarChart>
    </ChartBox>
  );
}

export function Lines<T extends object>({ data, x, series, fmt = compact, height }: {
  data: T[]; x: keyof T & string; series: { key: keyof T & string; name: string; dashed?: boolean }[]; fmt?: (v: number) => string; height?: number;
}) {
  return (
    <ChartBox height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey={x} tick={AXIS} axisLine={{ stroke: GRID }} tickLine={false} />
        <YAxis tick={AXIS} tickFormatter={fmt} width={52} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} formatter={(v: number) => fmt(v)} />
        <Legend iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
        {series.map((s, i) => <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={SERIES[i]} strokeWidth={2} strokeDasharray={s.dashed ? "5 4" : undefined} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: "#fff" }} />)}
      </LineChart>
    </ChartBox>
  );
}
