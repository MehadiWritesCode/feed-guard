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

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";
import type { User } from "@supabase/supabase-js";
import {
  fetchWeeklyReport,
  fetchSessions,
  fetchMoodData,
  waitForFeedGuardData,
} from "@/lib/api";
import MoodChart from "@/components/charts/MoodChart";
import ScreenTimeChart from "@/components/charts/ScreenTimeChart";

interface Stats {
  total_posts: number;
  harmful_content: number;
  average_screen_time: number;
  addiction_risk: number;
  sessions_count?: number;
  echo_chamber_score?: number;
  mood_trend?: string;
  avg_clickbait_score?: number;
  avg_toxicity_score?: number;
  dominant_emotion?: string | null;
  emotion_breakdown?: Record<string, number>;
}

interface Session {
  id: string;
  user_id: string;
  start_time: string;
  end_time: string | null;
  posts_analyzed: number;
  harmful_posts_count: number;
  total_screen_time?: number;
}

interface MoodEntry {
  id: string;
  mood_score: number;
  date: string;
  content_exposure?: string;
}

export default function Dashboard() {
  const router = useRouter();
  const supabase = createClient();

  const [user, setUser] = useState<User | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [moodData, setMoodData] = useState<MoodEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [extensionActive, setExtensionActive] = useState(false);
  const [mounted, setMounted] = useState(false);

  // Fix hydration: only run after component mounts on client
  useEffect(() => {
    setMounted(true);
  }, []);

  // app-injector.js যদি প্রথম postMessage মিস করে (timing issue), এটা আবার
  // চাইলে (REQUEST_AUTH_USER_ID) আমরা আবার পাঠাবো
  useEffect(() => {
    const handleRequest = async (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (event.data?.source !== "feedguard-extension") return;
      if (event.data?.type !== "REQUEST_AUTH_USER_ID") return;

      const {
        data: { session },
      } = await supabase.auth.getSession();

      window.postMessage(
        {
          source: "feedguard-dashboard",
          type: "AUTH_USER_ID",
          userId: session?.user?.id ?? null,
        },
        window.location.origin,
      );
    };

    window.addEventListener("message", handleRequest);
    return () => window.removeEventListener("message", handleRequest);
  }, [supabase]);

  useEffect(() => {
    if (!mounted) return;

    const initializeDashboard = async () => {
      try {
        setLoading(true);
        setError(null);

        // Check if authenticated with Supabase
        const {
          data: { session },
        } = await supabase.auth.getSession();

        if (!session?.user) {
          console.log("❌ Not authenticated, redirecting to login");
          router.push("/");
          return;
        }

        setUser(session.user);
        console.log("✅ Authenticated user:", session.user.email);

        // real UUID সরাসরি Supabase session থেকে — extension-এর উপর নির্ভর করা হচ্ছে না
        const realUserId = session.user.id;

        // এই অ্যাপ cookie-based (SSR) Supabase auth ব্যবহার করে, তাই
        // localStorage-এ session থাকে না — app-injector.js content script
        // থেকে সরাসরি পড়া যায় না। তাই postMessage দিয়ে সরাসরি পাঠানো হচ্ছে।
        window.postMessage(
          {
            source: "feedguard-dashboard",
            type: "AUTH_USER_ID",
            userId: realUserId,
          },
          window.location.origin,
        );
        console.log("📤 Broadcasted real UUID via postMessage:", realUserId);

        // Extension আছে কিনা চেক করা হচ্ছে শুধু UI status দেখানোর জন্য;
        // না থাকলেও dashboard লোড হবে, শুধু session/posts data ফাঁকা থাকবে।
        const dataAvailable = await waitForFeedGuardData(2000);
        setExtensionActive(dataAvailable);

        if (!dataAvailable) {
          console.warn(
            "⚠️ FeedGuard extension not detected — showing dashboard with account data only",
          );
        }

        // Fetch all data in parallel using the real Supabase UUID
        console.log("📊 Fetching dashboard data for user:", realUserId);
        const [reportData, sessionsData, moodDataResult] = await Promise.all([
          fetchWeeklyReport(realUserId),
          fetchSessions(realUserId),
          fetchMoodData(realUserId, 7),
        ]);

        // Update stats
        if (reportData) {
          console.log("✅ Stats loaded:", reportData);
          setStats(reportData);
        } else {
          console.warn("⚠️ No stats data returned");
          setStats({
            total_posts: 0,
            harmful_content: 0,
            average_screen_time: 0,
            addiction_risk: 0,
          });
        }

        // Update sessions
        if (sessionsData && sessionsData.length > 0) {
          console.log("✅ Sessions loaded:", sessionsData.length);
          setSessions(sessionsData);
        } else {
          console.log("ℹ️ No sessions found");
          setSessions([]);
        }

        // Update mood data
        if (moodDataResult && moodDataResult.length > 0) {
          console.log("✅ Mood data loaded:", moodDataResult.length);
          setMoodData(moodDataResult);
        } else {
          console.log("ℹ️ No mood data found");
          setMoodData([]);
        }

        setLoading(false);
      } catch (err) {
        console.error("❌ Error initializing dashboard:", err);
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load dashboard. Please refresh and try again.",
        );
        setLoading(false);
      }
    };

    initializeDashboard();
  }, [mounted, supabase, router]);

  const handleLogout = async () => {
    window.postMessage(
      { source: "feedguard-dashboard", type: "AUTH_USER_ID", userId: null },
      window.location.origin,
    );
    await supabase.auth.signOut();
    router.push("/");
  };

  const handleRetry = () => {
    setError(null);
    setLoading(true);
    window.location.reload();
  };

  // Loading state
  if (!mounted || loading) {
    return (
      <div className="min-h-screen bg-black text-white flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
          <p className="text-lg mb-2">Loading your dashboard...</p>
          <p className="text-gray-400 text-sm">Fetching your data</p>
        </div>
      </div>
    );
  }

  // Hard error state (auth/API failure — extension না থাকা এটার কারণ না আর)
  if (error) {
    return (
      <div className="min-h-screen bg-black text-white flex items-center justify-center">
        <div className="text-center max-w-md mx-auto px-4">
          <div className="text-5xl mb-4">⚠️</div>
          <p className="text-red-400 mb-4 font-semibold">
            Something went wrong
          </p>
          <p className="text-gray-300 mb-6 leading-relaxed">{error}</p>

          <div className="flex gap-2 justify-center">
            <button
              onClick={handleRetry}
              className="bg-blue-600 hover:bg-blue-700 px-6 py-2 rounded font-medium transition"
            >
              🔄 Retry
            </button>
            <button
              onClick={() => router.push("/")}
              className="bg-gray-700 hover:bg-gray-600 px-6 py-2 rounded font-medium transition"
            >
              Back to Home
            </button>
          </div>
        </div>
      </div>
    );
  }

  const hasData = (stats?.total_posts ?? 0) > 0;
  const toxicityPct = Math.round((stats?.avg_toxicity_score ?? 0) * 100);
  const clickbaitPct = Math.round((stats?.avg_clickbait_score ?? 0) * 100);

  // Plain-English takeaway line, derived from the model outputs
  let takeaway = "Your feed looks relatively balanced this week.";
  if (hasData) {
    if (toxicityPct > 30) {
      takeaway =
        "Your feed has a noticeable amount of toxic content this week.";
    } else if (clickbaitPct > 30) {
      takeaway = "Your feed leans heavily on clickbait-style headlines.";
    }
  }

  return (
    <div className="min-h-screen bg-black text-white">
      {/* Header */}
      <div className="bg-gray-900 border-b border-gray-800 px-6 py-4 flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold">🛡️ FeedGuard Dashboard</h1>
          <p className="text-gray-400 text-sm">
            Your weekly mental health report
          </p>
        </div>
        <div className="flex items-center gap-4">
          {user && (
            <div className="text-right">
              <p className="text-sm text-gray-300">{user.email}</p>
              <p className="text-xs text-gray-500">
                {sessions.length > 0
                  ? `${sessions.length} sessions`
                  : "No data yet"}
              </p>
            </div>
          )}
          <button
            onClick={handleLogout}
            className="bg-red-600 hover:bg-red-700 px-4 py-2 rounded text-sm font-medium transition"
          >
            Sign Out
          </button>
        </div>
      </div>

      {/* Extension not active banner  */}
      {!extensionActive && (
        <div className="bg-yellow-900/30 border-b border-yellow-800 px-6 py-3 text-sm text-yellow-300 flex items-center justify-between">
          <span>
            ⚠️ FeedGuard extension not detected. New session data will appear
            here once you browse Facebook.
          </span>
          <button
            onClick={handleRetry}
            className="underline hover:text-yellow-100"
          >
            Refresh
          </button>
        </div>
      )}

      {/* Main Content */}
      <div className="p-6 max-w-7xl mx-auto">
        {/* Stats Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          {/* Posts Analyzed */}
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-6 hover:border-gray-700 transition">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-400 text-sm font-medium">
                  Posts Analyzed
                </p>
                <p className="text-4xl font-bold mt-2">
                  {stats?.total_posts ?? 0}
                </p>
                <p className="text-gray-500 text-xs mt-1">This week</p>
              </div>
              <span className="text-4xl">⚡</span>
            </div>
          </div>

          {/* Harmful Content */}
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-6 hover:border-red-800 transition">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-400 text-sm font-medium">
                  Harmful Content
                </p>
                <p className="text-4xl font-bold text-red-500 mt-2">
                  {stats?.harmful_content ?? 0}
                </p>
                <p className="text-gray-500 text-xs mt-1">
                  {hasData ? `of ${stats?.total_posts} posts` : "Detected"}
                </p>
              </div>
              <span className="text-4xl">🚨</span>
            </div>
          </div>

          {/* Screen Time */}
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-6 hover:border-gray-700 transition">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-400 text-sm font-medium">Screen Time</p>
                <p className="text-4xl font-bold mt-2">
                  {stats?.average_screen_time ?? 0}
                  <span className="text-lg">min</span>
                </p>
                <p className="text-gray-500 text-xs mt-1">
                  Average per session
                </p>
              </div>
              <span className="text-4xl">📱</span>
            </div>
          </div>

          {/* Addiction Risk */}
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-6 hover:border-orange-800 transition">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-400 text-sm font-medium">
                  Addiction Risk
                </p>
                <p className="text-4xl font-bold text-orange-500 mt-2">
                  {Math.round((stats?.addiction_risk ?? 0) * 100)}%
                </p>
                <p className="text-gray-500 text-xs mt-1">
                  {hasData
                    ? `${stats?.harmful_content ?? 0} of ${stats?.total_posts ?? 0} posts were harmful`
                    : "No posts analyzed yet"}
                </p>
              </div>
              <span className="text-4xl">📊</span>
            </div>
          </div>
        </div>

        {/* Feed Breakdown — shows what the ML models actually found */}
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-6 mb-8">
          <h2 className="text-lg font-bold mb-1">What's In Your Feed</h2>
          <p className="text-gray-500 text-sm mb-6">
            {hasData
              ? `Based on ${stats?.total_posts} posts analyzed this week`
              : "Scroll through Facebook with the extension active to see your breakdown"}
          </p>

          {hasData ? (
            <>
              <div className="space-y-5">
                {/* Toxicity bar */}
                <div>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-300">
                      Toxic / harmful language
                    </span>
                    <span className="font-medium">{toxicityPct}%</span>
                  </div>
                  <div className="w-full bg-gray-800 rounded-full h-2">
                    <div
                      className="bg-red-500 h-2 rounded-full transition-all"
                      style={{ width: `${toxicityPct}%` }}
                    />
                  </div>
                </div>

                {/* Clickbait bar */}
                <div>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-300">Clickbait headlines</span>
                    <span className="font-medium">{clickbaitPct}%</span>
                  </div>
                  <div className="w-full bg-gray-800 rounded-full h-2">
                    <div
                      className="bg-yellow-500 h-2 rounded-full transition-all"
                      style={{ width: `${clickbaitPct}%` }}
                    />
                  </div>
                </div>

                {/* Dominant emotion */}
                {stats?.dominant_emotion && (
                  <div className="flex items-center justify-between pt-2 border-t border-gray-800">
                    <span className="text-gray-300 text-sm">
                      Most common emotion in your feed
                    </span>
                    <span className="bg-gray-800 px-3 py-1 rounded-full text-sm font-medium capitalize">
                      {stats.dominant_emotion}
                    </span>
                  </div>
                )}
              </div>

              <p className="text-gray-400 text-sm mt-6 pt-4 border-t border-gray-800">
                💡 {takeaway}
              </p>
            </>
          ) : (
            <div className="h-24 flex items-center justify-center text-gray-500 text-sm">
              No posts analyzed yet this week
            </div>
          )}
        </div>

        {/* Charts Section */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
            <h2 className="text-lg font-bold mb-4">Mood Trend (7 days)</h2>
            {moodData.length > 0 ? (
              <MoodChart data={moodData} />
            ) : (
              <div className="h-64 flex items-center justify-center text-gray-400 text-sm text-center px-4">
                No mood data yet. Log your mood to see trends.
              </div>
            )}
          </div>
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
            <h2 className="text-lg font-bold mb-4">Daily Screen Time</h2>
            {sessions.length > 0 ? (
              <ScreenTimeChart sessions={sessions} />
            ) : (
              <div className="h-64 flex items-center justify-center text-gray-400 text-sm text-center px-4">
                No session data yet. Keep browsing Facebook!
              </div>
            )}
          </div>
        </div>

        {/* Recent Sessions */}
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-6">
          <div className="flex justify-between items-center mb-6">
            <h2 className="text-xl font-bold">Recent Sessions</h2>
            {sessions.length > 0 && (
              <span className="text-sm text-gray-400">
                Last 7 days • {sessions.length} total
              </span>
            )}
          </div>

          {sessions.length === 0 ? (
            <div className="text-center py-12">
              <p className="text-4xl mb-4">🔍</p>
              <p className="text-gray-300 font-medium mb-2">No Sessions Yet</p>
              <p className="text-gray-400 text-sm">
                Install the FeedGuard extension and scroll through Facebook to
                start tracking your browsing habits.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {sessions.map((session) => {
                const startDate = new Date(session.start_time);

                return (
                  <div
                    key={session.id}
                    className="bg-gray-800 rounded-lg p-4 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 hover:bg-gray-750 transition"
                  >
                    <div>
                      <p className="font-medium text-white">
                        📅{" "}
                        {startDate.toLocaleDateString("en-US", {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                      <p className="text-sm text-gray-400 mt-1">
                        ⚡ {session.posts_analyzed} posts analyzed
                        {session.total_screen_time
                          ? ` • ${session.total_screen_time} min`
                          : ""}
                      </p>
                    </div>
                    {session.harmful_posts_count > 0 ? (
                      <span className="bg-red-900/40 text-red-300 px-3 py-1 rounded text-sm font-medium border border-red-800 whitespace-nowrap">
                        🚨 {session.harmful_posts_count} harmful
                      </span>
                    ) : (
                      <span className="bg-green-900/40 text-green-300 px-3 py-1 rounded text-sm font-medium border border-green-800 whitespace-nowrap">
                        ✅ Safe session
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Footer info */}
        <div className="mt-8 text-center text-gray-500 text-xs">
          <p>
            💡 Data is synced from your FeedGuard extension. Last updated:{" "}
            {new Date().toLocaleTimeString()}
          </p>
        </div>
      </div>
    </div>
  );
}
