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
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface Session {
  id: string;
  user_id: string;
  start_time: string;
  end_time: string | null;
  posts_analyzed: number;
  harmful_posts_count: number;
  total_screen_time?: number; // minutes, per DB schema
}

interface ScreenTimeChartProps {
  sessions: Session[];
}

export default function ScreenTimeChart({ sessions }: ScreenTimeChartProps) {
  const byDay = new Map<string, { label: string; minutes: number }>();

  sessions.forEach((session) => {
    const dateObj = new Date(session.start_time);
    const isoKey = dateObj.toISOString().split("T")[0];
    const label = dateObj.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
    });
    const minutes = session.total_screen_time ?? 0;

    const existing = byDay.get(isoKey);
    byDay.set(isoKey, {
      label,
      minutes: (existing?.minutes ?? 0) + minutes,
    });
  });

  const chartData = Array.from(byDay.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([, { label, minutes }]) => ({
      day: label,
      hours: Math.round((minutes / 60) * 10) / 10,
    }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={chartData}>
        <CartesianGrid strokeDasharray="3 3" stroke="#444" />
        <XAxis dataKey="day" stroke="#999" />
        <YAxis stroke="#999" />
        <Tooltip
          contentStyle={{
            backgroundColor: "#1a1a1a",
            border: "1px solid #444",
            borderRadius: "6px",
          }}
          labelStyle={{ color: "#fff" }}
        />
        <Bar dataKey="hours" fill="#f59e0b" radius={[8, 8, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
