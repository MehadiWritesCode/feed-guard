"use client";

/*
 * FeedGuard - An AI-powered Chrome extension that protects your mental health on Facebook.
 * Copyright (C) 2026 Md. Mehadi Hasan
 *
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * Licensed under the GNU AGPL-3.0-only, with additional terms under
 * Section 7 of the AGPL-3.0. See LICENSE and NOTICE for details.
 *
 * Original Author: Md. Mehadi Hasan
 */

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface MoodEntry {
  id: string;
  mood_score: number;
  date: string;
  content_exposure?: string;
}

interface MoodChartProps {
  data: MoodEntry[];
}

export default function MoodChart({ data }: MoodChartProps) {
  // date অনুযায়ী sort করে chart-friendly ফরম্যাটে রূপান্তর
  const chartData = [...data]
    .sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime())
    .map((entry) => ({
      day: new Date(entry.date).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
      }),
      mood: entry.mood_score,
    }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={chartData}>
        <CartesianGrid strokeDasharray="3 3" stroke="#444" />
        <XAxis dataKey="day" stroke="#999" />
        <YAxis stroke="#999" domain={[0, 100]} />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1a1a1a",
            border: "1px solid #444",
            borderRadius: "6px",
          }}
          labelStyle={{ color: "#fff" }}
        />
        <Line
          type="monotone"
          dataKey="mood"
          stroke="#60a5fa"
          dot={{ fill: "#60a5fa", r: 4 }}
          strokeWidth={2}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
