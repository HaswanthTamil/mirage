"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MetricPoint } from "@/lib/api/types";

const axis = { fill: "#87918a", fontSize: 10, fontFamily: "IBM Plex Mono" };
const grid = { stroke: "#343b37", strokeDasharray: "3 5" };
const tooltipStyle = {
  background: "#202522",
  border: "1px solid #414a44",
  borderRadius: 4,
  color: "#e8ebe4",
  fontSize: 11,
};

export function DomainBarChart({ data }: { data: MetricPoint[] }) {
  if (!data.some((item) => item.value !== null))
    return (
      <div className="chart-empty">
        No evaluated challenges yet. Domain accuracy will appear here.
      </div>
    );
  return (
    <div className="chart-box tall">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 4, right: 12, bottom: 4, left: 2 }}
        >
          <CartesianGrid horizontal={false} stroke={grid.stroke} />
          <XAxis
            type="number"
            domain={[0, 100]}
            tick={axis}
            tickLine={false}
            axisLine={false}
            unit="%"
          />
          <YAxis
            type="category"
            dataKey="label"
            width={126}
            tick={axis}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            formatter={(value) => [`${value ?? "N/A"}%`, "Accuracy"]}
          />
          <Bar
            dataKey="value"
            fill="#9bb36f"
            radius={[0, 3, 3, 0]}
            barSize={13}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DifficultyChart({ data }: { data: MetricPoint[] }) {
  if (!data.some((item) => item.value !== null))
    return (
      <div className="chart-empty">
        Difficulty scores are N/A until a run has evaluated challenges.
      </div>
    );
  return (
    <div className="chart-box short">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          margin={{ top: 12, right: 4, bottom: 0, left: -20 }}
        >
          <CartesianGrid vertical={false} stroke={grid.stroke} />
          <XAxis
            dataKey="label"
            tick={axis}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            domain={[0, 100]}
            tick={axis}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            formatter={(value) => [`${value ?? "N/A"}%`, "Accuracy"]}
          />
          <Bar
            dataKey="value"
            fill="#90b8c2"
            radius={[3, 3, 0, 0]}
            barSize={32}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function LatencyChart({
  data,
}: {
  data: Array<{ range: string; count: number }>;
}) {
  return (
    <div className="chart-box short">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          margin={{ top: 10, right: 4, bottom: 0, left: -20 }}
        >
          <CartesianGrid vertical={false} stroke={grid.stroke} />
          <XAxis
            dataKey="range"
            tick={axis}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            allowDecimals={false}
            tick={axis}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip contentStyle={tooltipStyle} />
          <Bar
            dataKey="count"
            name="Challenges"
            fill="#d18463"
            radius={[3, 3, 0, 0]}
            barSize={27}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CapabilityRadar({ data }: { data: MetricPoint[] }) {
  if (!data.some((item) => item.value !== null))
    return (
      <div className="chart-empty">
        Capability radar is N/A without evaluated domains.
      </div>
    );
  return (
    <div className="chart-box tall">
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data} outerRadius="72%">
          <PolarGrid stroke="#414944" />
          <PolarAngleAxis dataKey="label" tick={{ ...axis, fontSize: 9 }} />
          <PolarRadiusAxis
            angle={30}
            domain={[0, 100]}
            tick={axis}
            tickCount={5}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            formatter={(value) => [`${value ?? "N/A"}%`, "Accuracy"]}
          />
          <Radar
            dataKey="value"
            stroke="#c8d88c"
            fill="#9bb36f"
            fillOpacity={0.28}
            isAnimationActive={false}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
