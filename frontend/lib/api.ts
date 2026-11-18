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

// frontend/lib/api.ts
// API functions to communicate with backend

import { createClient } from "@/lib/supabase/client";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// FeedGuard extension এখন শুধু session/posts status inject করে —
// userId আর এখান থেকে আসে না, সেটা সরাসরি Supabase auth থেকে আসে।
interface FeedGuardData {
  sessionId?: string;
  postsAnalyzed?: number;
  harmfulCount?: number;
}

declare global {
  interface Window {
    __feedguard_data__?: FeedGuardData;
  }
}

type UserSettings = Partial<{
  notifications_enabled: boolean;
  daily_screen_time_limit: number;
  harmful_content_filter: boolean;
  theme: "light" | "dark" | "system";
  [key: string]: unknown;
}>;

// Real user ID — এখন সরাসরি Supabase Auth session.user.id থেকে আসে।
export async function getUserId(): Promise<string | null> {
  if (typeof window === "undefined") {
    return null;
  }

  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  return session?.user?.id ?? null;
}

export function getSessionId(): string | null {
  if (typeof window === "undefined") {
    return null;
  }

  return window.__feedguard_data__?.sessionId || null;
}

export function isFeedGuardDataAvailable(): boolean {
  if (typeof window === "undefined") {
    return false;
  }

  return window.__feedguard_data__ !== undefined;
}

export function waitForFeedGuardData(timeoutMs = 3000): Promise<boolean> {
  return new Promise((resolve) => {
    const startTime = Date.now();
    const checkInterval = 50;

    const checkData = () => {
      if (isFeedGuardDataAvailable()) {
        console.log("✅ FeedGuard extension detected");
        resolve(true);
        return;
      }

      if (Date.now() - startTime > timeoutMs) {
        console.warn("⚠️ FeedGuard extension not detected after timeout");
        resolve(false);
        return;
      }

      setTimeout(checkData, checkInterval);
    };

    checkData();
  });
}

export async function fetchWeeklyReport(userId: string) {
  if (!userId) {
    console.error("❌ Cannot fetch report: no userId");
    return null;
  }

  try {
    const response = await fetch(
      `${API_BASE_URL}/report/weekly?user_id=${encodeURIComponent(userId)}`,
      { method: "GET", headers: { "Content-Type": "application/json" } },
    );

    if (!response.ok) {
      console.error(`❌ Failed to fetch report: ${response.status}`);
      return null;
    }

    const data = await response.json();
    console.log("✅ Weekly report fetched:", data);

    return {
      total_posts: data.total_posts_analyzed || 0,
      harmful_content: data.harmful_content_detected || 0,
      average_screen_time: data.average_screen_time || 0,
      addiction_risk: data.addiction_risk || 0,
      echo_chamber_score: data.echo_chamber_score || 0,
      mood_trend: data.mood_trend || "neutral",
    };
  } catch (error) {
    console.error("❌ Error fetching weekly report:", error);
    return null;
  }
}

export async function fetchSessions(userId: string) {
  if (!userId) {
    console.error("❌ Cannot fetch sessions: no userId");
    return [];
  }

  try {
    const response = await fetch(
      `${API_BASE_URL}/sessions?user_id=${encodeURIComponent(userId)}`,
      { method: "GET", headers: { "Content-Type": "application/json" } },
    );

    if (!response.ok) {
      console.error(`❌ Failed to fetch sessions: ${response.status}`);
      return [];
    }

    const data = await response.json();
    console.log("✅ Sessions fetched:", data);
    return data.sessions || [];
  } catch (error) {
    console.error("❌ Error fetching sessions:", error);
    return [];
  }
}

export async function fetchMoodData(userId: string, days = 7) {
  if (!userId) {
    console.error("❌ Cannot fetch mood data: no userId");
    return [];
  }

  try {
    const response = await fetch(
      `${API_BASE_URL}/mood?user_id=${encodeURIComponent(userId)}&days=${days}`,
      { method: "GET", headers: { "Content-Type": "application/json" } },
    );

    if (!response.ok) {
      console.error(`❌ Failed to fetch mood data: ${response.status}`);
      return [];
    }

    const data = await response.json();
    console.log("✅ Mood data fetched:", data);
    return data.mood_entries || [];
  } catch (error) {
    console.error("❌ Error fetching mood data:", error);
    return [];
  }
}

export async function saveMoodEntry(
  userId: string,
  moodScore: number,
  contentExposure?: string,
) {
  if (!userId) {
    console.error("❌ Cannot save mood: no userId");
    return false;
  }

  if (moodScore < 0 || moodScore > 100) {
    console.error("❌ Invalid mood score (must be 0-100)");
    return false;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/mood`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_id: userId,
        mood_score: moodScore,
        content_exposure: contentExposure || null,
      }),
    });

    if (!response.ok) {
      console.error(`❌ Failed to save mood: ${response.status}`);
      return false;
    }

    console.log("✅ Mood entry saved");
    return true;
  } catch (error) {
    console.error("❌ Error saving mood entry:", error);
    return false;
  }
}

export async function getUserSettings(userId: string) {
  if (!userId) {
    console.error("❌ Cannot fetch settings: no userId");
    return null;
  }

  try {
    const response = await fetch(
      `${API_BASE_URL}/settings?user_id=${encodeURIComponent(userId)}`,
      { method: "GET", headers: { "Content-Type": "application/json" } },
    );

    if (!response.ok) {
      console.error(`❌ Failed to fetch settings: ${response.status}`);
      return null;
    }

    const data = await response.json();
    console.log("✅ User settings fetched:", data);
    return data;
  } catch (error) {
    console.error("❌ Error fetching user settings:", error);
    return null;
  }
}

export async function updateUserSettings(
  userId: string,
  settings: UserSettings,
) {
  if (!userId) {
    console.error("❌ Cannot update settings: no userId");
    return false;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/settings`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId, ...settings }),
    });

    if (!response.ok) {
      console.error(`❌ Failed to update settings: ${response.status}`);
      return false;
    }

    console.log("✅ Settings updated");
    return true;
  } catch (error) {
    console.error("❌ Error updating settings:", error);
    return false;
  }
}
