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

export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[];

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: "14.5";
  };
  public: {
    Tables: {
      analyzed_posts: {
        Row: {
          clickbait_score: number | null;
          created_at: string | null;
          emotion_label: string | null;
          id: string;
          is_harmful: boolean | null;
          political_bias: number | null;
          post_text: string | null;
          sentiment_score: number | null;
          session_id: string;
          user_id: string;
        };
        Insert: {
          clickbait_score?: number | null;
          created_at?: string | null;
          emotion_label?: string | null;
          id?: string;
          is_harmful?: boolean | null;
          political_bias?: number | null;
          post_text?: string | null;
          sentiment_score?: number | null;
          session_id: string;
          user_id: string;
        };
        Update: {
          clickbait_score?: number | null;
          created_at?: string | null;
          emotion_label?: string | null;
          id?: string;
          is_harmful?: boolean | null;
          political_bias?: number | null;
          post_text?: string | null;
          sentiment_score?: number | null;
          session_id?: string;
          user_id?: string;
        };
        Relationships: [
          {
            foreignKeyName: "analyzed_posts_session_id_fkey";
            columns: ["session_id"];
            isOneToOne: false;
            referencedRelation: "sessions";
            referencedColumns: ["id"];
          },
          {
            foreignKeyName: "analyzed_posts_user_id_fkey";
            columns: ["user_id"];
            isOneToOne: false;
            referencedRelation: "users";
            referencedColumns: ["id"];
          },
        ];
      };
      mood_tracking: {
        Row: {
          content_exposure: string | null;
          created_at: string | null;
          date: string | null;
          id: string;
          mood_score: number | null;
          user_id: string;
        };
        Insert: {
          content_exposure?: string | null;
          created_at?: string | null;
          date?: string | null;
          id?: string;
          mood_score?: number | null;
          user_id: string;
        };
        Update: {
          content_exposure?: string | null;
          created_at?: string | null;
          date?: string | null;
          id?: string;
          mood_score?: number | null;
          user_id?: string;
        };
        Relationships: [
          {
            foreignKeyName: "mood_tracking_user_id_fkey";
            columns: ["user_id"];
            isOneToOne: false;
            referencedRelation: "users";
            referencedColumns: ["id"];
          },
        ];
      };
      sessions: {
        Row: {
          created_at: string | null;
          end_time: string | null;
          harmful_posts_count: number | null;
          id: string;
          posts_analyzed: number | null;
          start_time: string | null;
          total_screen_time: number | null;
          user_id: string;
        };
        Insert: {
          created_at?: string | null;
          end_time?: string | null;
          harmful_posts_count?: number | null;
          id?: string;
          posts_analyzed?: number | null;
          start_time?: string | null;
          total_screen_time?: number | null;
          user_id: string;
        };
        Update: {
          created_at?: string | null;
          end_time?: string | null;
          harmful_posts_count?: number | null;
          id?: string;
          posts_analyzed?: number | null;
          start_time?: string | null;
          total_screen_time?: number | null;
          user_id?: string;
        };
        Relationships: [
          {
            foreignKeyName: "sessions_user_id_fkey";
            columns: ["user_id"];
            isOneToOne: false;
            referencedRelation: "users";
            referencedColumns: ["id"];
          },
        ];
      };
      user_settings: {
        Row: {
          auto_analyze: boolean | null;
          created_at: string | null;
          detox_end_time: string | null;
          detox_mode: boolean | null;
          detox_start_time: string | null;
          id: string;
          min_confidence: number | null;
          show_badges: boolean | null;
          updated_at: string | null;
          user_id: string;
        };
        Insert: {
          auto_analyze?: boolean | null;
          created_at?: string | null;
          detox_end_time?: string | null;
          detox_mode?: boolean | null;
          detox_start_time?: string | null;
          id?: string;
          min_confidence?: number | null;
          show_badges?: boolean | null;
          updated_at?: string | null;
          user_id: string;
        };
        Update: {
          auto_analyze?: boolean | null;
          created_at?: string | null;
          detox_end_time?: string | null;
          detox_mode?: boolean | null;
          detox_start_time?: string | null;
          id?: string;
          min_confidence?: number | null;
          show_badges?: boolean | null;
          updated_at?: string | null;
          user_id?: string;
        };
        Relationships: [
          {
            foreignKeyName: "user_settings_user_id_fkey";
            columns: ["user_id"];
            isOneToOne: true;
            referencedRelation: "users";
            referencedColumns: ["id"];
          },
        ];
      };
      users: {
        Row: {
          created_at: string | null;
          email: string;
          id: string;
          updated_at: string | null;
          username: string | null;
        };
        Insert: {
          created_at?: string | null;
          email: string;
          id?: string;
          updated_at?: string | null;
          username?: string | null;
        };
        Update: {
          created_at?: string | null;
          email?: string;
          id?: string;
          updated_at?: string | null;
          username?: string | null;
        };
        Relationships: [];
      };
      weekly_reports: {
        Row: {
          addiction_risk: number | null;
          average_screen_time: number | null;
          created_at: string | null;
          echo_chamber_score: number | null;
          harmful_content_detected: number | null;
          id: string;
          mood_trend: string | null;
          total_posts_analyzed: number | null;
          user_id: string;
          week_end: string | null;
          week_start: string | null;
        };
        Insert: {
          addiction_risk?: number | null;
          average_screen_time?: number | null;
          created_at?: string | null;
          echo_chamber_score?: number | null;
          harmful_content_detected?: number | null;
          id?: string;
          mood_trend?: string | null;
          total_posts_analyzed?: number | null;
          user_id: string;
          week_end?: string | null;
          week_start?: string | null;
        };
        Update: {
          addiction_risk?: number | null;
          average_screen_time?: number | null;
          created_at?: string | null;
          echo_chamber_score?: number | null;
          harmful_content_detected?: number | null;
          id?: string;
          mood_trend?: string | null;
          total_posts_analyzed?: number | null;
          user_id?: string;
          week_end?: string | null;
          week_start?: string | null;
        };
        Relationships: [
          {
            foreignKeyName: "weekly_reports_user_id_fkey";
            columns: ["user_id"];
            isOneToOne: false;
            referencedRelation: "users";
            referencedColumns: ["id"];
          },
        ];
      };
    };
    Views: {
      [_ in never]: never;
    };
    Functions: {
      [_ in never]: never;
    };
    Enums: {
      [_ in never]: never;
    };
    CompositeTypes: {
      [_ in never]: never;
    };
  };
};

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">;

type DefaultSchema = DatabaseWithoutInternals[Extract<
  keyof Database,
  "public"
>];

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals;
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals;
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R;
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R;
      }
      ? R
      : never
    : never;

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals;
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals;
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I;
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I;
      }
      ? I
      : never
    : never;

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals;
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals;
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U;
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U;
      }
      ? U
      : never
    : never;

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals;
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals;
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never;

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals;
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals;
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never;

export const Constants = {
  public: {
    Enums: {},
  },
} as const;
