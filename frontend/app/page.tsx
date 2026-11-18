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

export default function Home() {
  const router = useRouter();
  const supabase = createClient();
  const [loading, setLoading] = useState(false);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Check if already logged in
  useEffect(() => {
    const checkAuth = async () => {
      try {
        const {
          data: { session },
        } = await supabase.auth.getSession();
        if (session?.user) {
          setUser(session.user);
          router.push("/dashboard");
          return;
        }
      } catch (err) {
        console.error("Auth check error:", err);
        // Silent fail here is fine — just show the login screen
      } finally {
        setCheckingAuth(false);
      }
    };
    checkAuth();
  }, [supabase, router]);

  const handleGoogleSignIn = async () => {
    try {
      setLoading(true);
      setError(null);

      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo: `${window.location.origin}/dashboard`,
        },
      });

      if (error) {
        console.error("Sign in error:", error);
        setError("Couldn't sign in with Google. Please try again.");
        setLoading(false);
      }
      // On success, browser redirects away — no need to setLoading(false)
    } catch (err) {
      console.error("Error:", err);
      setError(
        "Something went wrong. Please check your connection and try again.",
      );
      setLoading(false);
    }
  };

  // Brief loading state while checking existing session
  if (checkingAuth) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-black">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-black text-white">
      <div className="max-w-md w-full px-6">
        {/* Header */}
        <div className="text-center mb-12">
          <h1 className="text-5xl font-bold mb-2">🛡️</h1>
          <h2 className="text-3xl font-bold mb-2">FeedGuard</h2>
          <p className="text-gray-400 text-lg">
            Protect Your Mental Health Online
          </p>
        </div>

        {/* Description */}
        <div className="bg-gray-900 rounded-lg p-6 mb-8">
          <p className="text-gray-300 text-sm leading-relaxed">
            FeedGuard is an AI-powered Chrome extension that detects harmful
            content on Facebook and protects your mental wellbeing.
          </p>
        </div>

        {/* Features */}
        <div className="space-y-3 mb-8">
          <div className="flex gap-3 text-sm">
            <span>✨</span>
            <span>Real-time harmful content detection</span>
          </div>
          <div className="flex gap-3 text-sm">
            <span>📊</span>
            <span>Track your mental health patterns</span>
          </div>
          <div className="flex gap-3 text-sm">
            <span>🧠</span>
            <span>AI-powered mental health insights</span>
          </div>
        </div>

        {/* Error message — inline, not a popup */}
        {error && (
          <div className="bg-red-900/30 border border-red-800 text-red-300 text-sm rounded-lg px-4 py-3 mb-4">
            ⚠️ {error}
          </div>
        )}

        {/* Sign In Button */}
        <button
          onClick={handleGoogleSignIn}
          disabled={loading}
          className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white font-bold py-3 px-4 rounded-lg flex items-center justify-center gap-3 transition-all"
        >
          {loading ? (
            <>
              <span className="animate-spin">⏳</span>
              Signing in...
            </>
          ) : (
            <>🔐 Sign in with Google</>
          )}
        </button>

        {/* Footer */}
        <p className="text-center text-gray-500 text-xs mt-6">
          By signing in, you agree to our Terms of Service and Privacy Policy
        </p>
      </div>
    </div>
  );
}
