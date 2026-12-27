import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function PassFailPie({ data }) {
  const colors = ["#10b981", "#f43f5e"];
  const total = (data || []).reduce((acc, d) => acc + (d.value || 0), 0);
  if (!total) {
    return <p className="text-sm text-slate-400 py-14 text-center">No completed attempts yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart>
        <Pie
          data={data}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="50%"
          innerRadius={62}
          outerRadius={92}
          paddingAngle={4}
        >
          {data.map((entry, idx) => (
            <Cell key={entry.name} fill={colors[idx % colors.length]} />
          ))}
        </Pie>
        <Tooltip />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function TopicAccuracyBar({ data, nameKey = "topic_name", valueKey = "accuracy" }) {
  if (!data || !data.length) {
    return <p className="text-sm text-slate-400 py-14 text-center">No graded topic data available yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={270}>
      <BarChart data={data} margin={{ top: 10, right: 16, left: -12, bottom: 24 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
        <XAxis
          dataKey={nameKey}
          tick={{ fontSize: 11, fill: "#475569" }}
          interval={0}
          angle={-15}
          textAnchor="end"
          tickFormatter={(v) => (v && v.length > 16 ? `${v.slice(0, 15)}…` : v)}
        />
        <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} unit="%" />
        <Tooltip formatter={(val) => [`${val}%`, "Accuracy"]} />
        <ReferenceLine y={50} stroke="#f43f5e" strokeDasharray="4 4" label={{ value: "50% Target", fontSize: 10, fill: "#e11d48", position: "insideTopRight" }} />
        <Bar dataKey={valueKey} radius={[6, 6, 0, 0]} maxBarSize={48}>
          {data.map((entry, idx) => (
            <Cell key={idx} fill={entry[valueKey] < 50 ? "#f43f5e" : "#4f46e5"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function ScoreTrendLine({ data }) {
  if (!data || !data.length) {
    return <p className="text-sm text-slate-400 py-14 text-center">Complete an assessment to see your score trend.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={270}>
      <LineChart data={data} margin={{ top: 10, right: 16, left: -12, bottom: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
        <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#475569" }} />
        <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} unit="%" />
        <Tooltip formatter={(val) => [`${val}%`, "Score"]} />
        <ReferenceLine y={50} stroke="#f43f5e" strokeDasharray="4 4" />
        <Line
          type="monotone"
          dataKey="percentage"
          stroke="#4f46e5"
          strokeWidth={2.5}
          dot={{ r: 5, fill: "#4f46e5", strokeWidth: 2, stroke: "#fff" }}
          activeDot={{ r: 7 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function CourseComparisonBar({ data }) {
  if (!data || !data.length) {
    return <p className="text-sm text-slate-400 py-14 text-center">No courses yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 10, right: 16, left: -12, bottom: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
        <XAxis dataKey="code" tick={{ fontSize: 12, fill: "#475569" }} />
        <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
        <Tooltip />
        <Legend />
        <Bar dataKey="students" name="Students" fill="#4f46e5" radius={[6, 6, 0, 0]} maxBarSize={38} />
        <Bar dataKey="avg_score" name="Avg Score %" fill="#10b981" radius={[6, 6, 0, 0]} maxBarSize={38} />
      </BarChart>
    </ResponsiveContainer>
  );
}
