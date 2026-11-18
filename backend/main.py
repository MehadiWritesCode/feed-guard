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

from fastapi import FastAPI, HTTPException, Query, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client
import uuid
import json
from datetime import datetime, timezone, timedelta
import os
from dotenv import load_dotenv
import jwt
import logging

logging.basicConfig(level=logging.INFO)

from models import toxicity, clickbait, emotion, sentiment, fake_news

load_dotenv()

# Supabase setup
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": "ok", "models": "loaded"}

@app.post("/sessions/start")
def start_session(user_id: str = Query(...)):
    """Start new session"""
    try:
        # Create session with user_id from auth
        session_id = str(uuid.uuid4())

        result = supabase.table("sessions").insert({
            "id": session_id,
            "user_id": user_id,
            "start_time": datetime.now(timezone.utc).isoformat(),
            "posts_analyzed": 0,
            "harmful_posts_count": 0
        }).execute()

        print(f"✅ Session created: {session_id} for user: {user_id}")
        return {"session_id": session_id, "status": "started"}
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/analyze/clickbait")
async def analyze_clickbait(request: Request):

    try:
        raw_body = await request.body()
        payload = json.loads(raw_body) if raw_body else {}

        text = payload.get("text", "")
        user_id = payload.get("user_id")
        session_id = payload.get("session_id")

        if not user_id or not session_id:
            raise HTTPException(status_code=400, detail="user_id and session_id are required")

        tox = toxicity.predict(text)
        cb = clickbait.predict(text)
        emo = emotion.predict(text)
        sent = sentiment.predict(emo)
        fn = fake_news.predict(text)  # computed fresh each time, not stored in DB

        harmful_score = (
            0.25 * cb["clickbait_score"]
            + 0.35 * tox["toxicity_score"]
            + 0.2 * emo["negative_emotion_score"]
            + 0.2 * fn["fake_news_score"]
        )
        is_harmful = harmful_score > 0.6

        supabase.table("analyzed_posts").insert({
            "id": str(uuid.uuid4()),
            "session_id": session_id,
            "user_id": user_id,
            "post_text": text[:500] if text else "",
            "clickbait_score": cb["clickbait_score"],
            "toxicity_score": tox["toxicity_score"],
            "emotion_label": emo["dominant_emotion"],
            "sentiment_score": sent["sentiment_score"],
            "is_harmful": is_harmful,
            "created_at": datetime.now(timezone.utc).isoformat()
        }).execute()

        preview = text.strip().replace("\n", " ")[:60]
        print(f"📊 \"{preview}...\" — clickbait={cb['clickbait_score']}, toxicity={tox['toxicity_score']}, "
              f"emotion={emo['dominant_emotion']}, sentiment={sent['sentiment_label']}, "
              f"fake_news={fn['fake_news_score']} (lang={fn.get('lang', '-')}), harmful={is_harmful}")

        return {
            "score": harmful_score,
            "is_harmful": is_harmful,
            "toxicity": tox,
            "clickbait": cb,
            "emotion": emo,
            "sentiment": sent,
            "fake_news": fn,
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/report/weekly")
def get_weekly_report(user_id: str):
    try:
        sessions_result = supabase.table("sessions")\
            .select("*").eq("user_id", user_id)\
            .order("created_at", desc=True).limit(7).execute()
        sessions = sessions_result.data or []

        posts_result = supabase.table("analyzed_posts")\
            .select("*").eq("user_id", user_id)\
            .order("created_at", desc=True).limit(100).execute()
        posts = posts_result.data or []
        harmful_posts = [p for p in posts if p.get('is_harmful')]

        total_posts = len(posts)
        harmful_count = len(harmful_posts)

        screen_times = [s.get("total_screen_time") or 0 for s in sessions]
        average_screen_time = round(sum(screen_times) / len(screen_times)) if screen_times else 0

        addiction_risk = round(harmful_count / total_posts, 2) if total_posts else 0

        avg_clickbait = round(sum(p.get("clickbait_score", 0) for p in posts) / total_posts, 3) if total_posts else 0
        avg_toxicity = round(sum(p.get("toxicity_score", 0) for p in posts) / total_posts, 3) if total_posts else 0

        emotion_counts = {}
        for p in posts:
            label = p.get("emotion_label")
            if label:
                emotion_counts[label] = emotion_counts.get(label, 0) + 1
        dominant_emotion = max(emotion_counts, key=emotion_counts.get) if emotion_counts else None

        mood_result = supabase.table("mood_tracking")\
            .select("*").eq("user_id", user_id)\
            .order("date", desc=True).limit(7).execute()
        mood_entries = mood_result.data or []
        mood_trend = "neutral"
        if len(mood_entries) >= 2:
            latest = mood_entries[0]["mood_score"]
            oldest = mood_entries[-1]["mood_score"]
            mood_trend = "improving" if latest > oldest else "declining" if latest < oldest else "neutral"

        return {
            "total_posts_analyzed": total_posts,
            "harmful_content_detected": harmful_count,
            "average_screen_time": average_screen_time,
            "addiction_risk": addiction_risk,
            "echo_chamber_score": 0,
            "mood_trend": mood_trend,
            "sessions_count": len(sessions),
            "avg_clickbait_score": avg_clickbait,
            "avg_toxicity_score": avg_toxicity,
            "dominant_emotion": dominant_emotion,
            "emotion_breakdown": emotion_counts,
        }
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
@app.get("/sessions")
def get_sessions(user_id: str):
    """Get all sessions for user"""
    try:
        result = supabase.table("sessions")\
            .select("*")\
            .eq("user_id", user_id)\
            .order("created_at", desc=True)\
            .execute()

        return {"sessions": result.data or []}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/sessions/{session_id}/end")
async def end_session(session_id: str, request: Request):

    try:
        raw_body = await request.body()
        payload = json.loads(raw_body) if raw_body else {}

        screen_time_minutes = payload.get("screen_time_minutes", 0)

        result = supabase.table("sessions").update({
            "end_time": datetime.now(timezone.utc).isoformat(),
            "total_screen_time": screen_time_minutes,
            "posts_analyzed": payload.get("posts_analyzed", 0),
            "harmful_posts_count": payload.get("harmful_posts_count", 0),
        }).eq("id", session_id).execute()

        print(f"✅ Session ended: {session_id} ({screen_time_minutes} min)")
        return {"status": "ended"}
    except Exception as e:
        print(f"❌ Error ending session: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/mood")
def get_mood(user_id: str, days: int = 7):

    try:
        since_date = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()

        result = supabase.table("mood_tracking")\
            .select("*")\
            .eq("user_id", user_id)\
            .gte("date", since_date)\
            .order("date", desc=False)\
            .execute()

        return {"mood_entries": result.data or []}
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/mood")
def save_mood(payload: dict):
    try:
        user_id = payload.get("user_id")
        mood_score = payload.get("mood_score")

        if not user_id:
            raise HTTPException(status_code=400, detail="user_id is required")
        if mood_score is None or not (0 <= mood_score <= 100):
            raise HTTPException(status_code=400, detail="mood_score must be between 0 and 100")

        result = supabase.table("mood_tracking").insert({
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "mood_score": mood_score,
            "content_exposure": payload.get("content_exposure"),
            "date": datetime.now(timezone.utc).date().isoformat(),
        }).execute()

        print(f"✅ Mood entry saved for user: {user_id}")
        return {"status": "saved"}
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/settings")
def get_settings(user_id: str):
    try:
        result = supabase.table("user_settings")\
            .select("*")\
            .eq("user_id", user_id)\
            .execute()

        if result.data:
            return result.data[0]

        default_settings = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "auto_analyze": True,
            "show_badges": True,
            "min_confidence": 0.5,
            "detox_mode": False,
        }
        insert_result = supabase.table("user_settings").insert(default_settings).execute()
        return insert_result.data[0] if insert_result.data else default_settings
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/settings")
def update_settings(payload: dict):
    try:
        user_id = payload.get("user_id")
        if not user_id:
            raise HTTPException(status_code=400, detail="user_id is required")

        updates = {k: v for k, v in payload.items() if k != "user_id"}
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()

        result = supabase.table("user_settings")\
            .update(updates)\
            .eq("user_id", user_id)\
            .execute()

        if not result.data:
            # No existing row — create one instead
            insert_payload = {"id": str(uuid.uuid4()), "user_id": user_id, **updates}
            supabase.table("user_settings").insert(insert_payload).execute()

        print(f"✅ Settings updated for user: {user_id}")
        return {"status": "updated"}
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
