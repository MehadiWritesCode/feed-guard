from fastapi import FastAPI, HTTPException,Query
from fastapi.middleware.cors import CORSMiddleware
from config import API_HOST, API_PORT
from database import get_supabase
from models.clickbait import detect_clickbait
from models.emotion import detect_emotion
from models.sentiment import analyze_sentiment
from datetime import datetime, timedelta
import uuid

app = FastAPI(title="FeedGuard API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

supabase = get_supabase()

@app.get("/health")
def health():
    return {"status": "ok", "models": "loaded"}

@app.post("/users/create")
def create_user(user_id: str = None, email: str = None):
    try:
        if not user_id:
            user_id = f"anon_{uuid.uuid4().hex[:12]}"

        existing = supabase.table("users").select("*").eq("id", user_id).execute()

        if existing.data:
            return {"user_id": user_id, "exists": True}

        supabase.table("users").insert({
            "id": user_id,
            "email": email or f"user_{user_id}@feedguard.local",
            "username": email.split("@")[0] if email else user_id[:10]
        }).execute()

        return {"user_id": user_id, "created": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/sessions/start")
def start_session(user_id: str = Query(...)):
    """Start new session"""
    try:
        session_id = str(uuid.uuid4())
        print(f"Creating session for user: {user_id}")

        result = supabase.table("sessions").insert({
            "id": session_id,
            "user_id": user_id,
            "start_time": datetime.utcnow().isoformat(),
            "posts_analyzed": 0,
            "harmful_posts_count": 0
        }).execute()

        print(f"Session created: {session_id}")
        return {"session_id": session_id, "status": "started"}
    except Exception as e:
        print(f"Error creating session: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    try:
        session_id = str(uuid.uuid4())

        supabase.table("sessions").insert({
            "id": session_id,
            "user_id": user_id,
            "start_time": datetime.utcnow().isoformat()
        }).execute()

        return {"session_id": session_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/sessions/{session_id}/end")
def end_session(session_id: str, screen_time_minutes: int = 0):
    try:
        supabase.table("sessions").update({
            "end_time": datetime.utcnow().isoformat(),
            "total_screen_time": screen_time_minutes
        }).eq("id", session_id).execute()

        return {"status": "ended"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/analyze/clickbait")
def analyze_clickbait_endpoint(text: str, user_id: str, session_id: str):
    try:
        result = detect_clickbait(text)
        is_harmful = result["score"] > 0.6

        supabase.table("analyzed_posts").insert({
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "session_id": session_id,
            "post_text": text[:500],
            "clickbait_score": result["score"],
            "is_harmful": is_harmful
        }).execute()

        return {
            "score": result["score"],
            "label": result["label"],
            "is_harmful": is_harmful
        }
    except Exception as e:
        print(f"Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/analyze/emotion")
def analyze_emotion_endpoint(text: str):
    try:
        result = detect_emotion(text)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/analyze/sentiment")
def analyze_sentiment_endpoint(text: str):
    try:
        result = analyze_sentiment(text)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/analyze/full")
def analyze_full(text: str, user_id: str, session_id: str):
    try:
        clickbait = detect_clickbait(text)
        emotion = detect_emotion(text)
        sentiment = analyze_sentiment(text)

        is_harmful = clickbait["score"] > 0.6

        supabase.table("analyzed_posts").insert({
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "session_id": session_id,
            "post_text": text[:500],
            "clickbait_score": clickbait["score"],
            "emotion_label": emotion["emotion"],
            "sentiment_score": sentiment["polarity"],
            "is_harmful": is_harmful
        }).execute()

        return {
            "clickbait": clickbait,
            "emotion": emotion,
            "sentiment": sentiment,
            "is_harmful": is_harmful
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/report/weekly")
def weekly_report(user_id: str):
    try:
        seven_days_ago = (datetime.utcnow() - timedelta(days=7)).isoformat()

        sessions = supabase.table("sessions").select(
            "id, total_screen_time, posts_analyzed, harmful_posts_count"
        ).eq("user_id", user_id).gt("created_at", seven_days_ago).execute()

        if not sessions.data:
            return {
                "totalPostsAnalyzed": 0,
                "harmfulContentDetected": 0,
                "averageScreenTime": 0,
                "echoChamberScore": 0,
                "addictionRisk": 0,
                "moodTrend": "stable"
            }

        total_posts = sum(s.get("posts_analyzed", 0) for s in sessions.data)
        total_harmful = sum(s.get("harmful_posts_count", 0) for s in sessions.data)
        avg_screen_time = sum(s.get("total_screen_time", 0) for s in sessions.data) // len(sessions.data) if sessions.data else 0

        return {
            "totalPostsAnalyzed": total_posts,
            "harmfulContentDetected": total_harmful,
            "averageScreenTime": avg_screen_time,
            "echoChamberScore": 72,
            "addictionRisk": 58,
            "moodTrend": "stable"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT)
