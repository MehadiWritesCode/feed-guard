from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from supabase import create_client
import uuid
from datetime import datetime, timezone
import os
from dotenv import load_dotenv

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

# ============= ENDPOINTS =============

@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": "ok", "models": "loaded"}

@app.post("/sessions/start")
def start_session(user_id: str = Query(...)):
    """Start new session"""
    try:
        # Step 1: Create user if not exists
        try:
            user_result = supabase.table("users").insert({
                "id": user_id,
                "username": f"user_{user_id[:10]}"
            }).execute()
            print(f"✅ User created: {user_id}")
        except Exception as e:
            if "duplicate" in str(e).lower() or "23505" in str(e):
                print(f"⚠️ User already exists: {user_id}")
            else:
                print(f"⚠️ User creation issue: {e}")
                # Continue anyway - user might exist

        # Step 2: Create session
        session_id = str(uuid.uuid4())

        session_result = supabase.table("sessions").insert({
            "id": session_id,
            "user_id": user_id,
            "start_time": datetime.now(timezone.utc).isoformat(),
            "posts_analyzed": 0,
            "harmful_posts_count": 0
        }).execute()

        print(f"✅ Session created: {session_id}")
        return {"session_id": session_id, "status": "started"}

    except Exception as e:
        print(f"❌ Error starting session: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    """Start new session"""
    try:
        # Create user if not exists
        try:
            supabase.table("users").insert({
                "id": user_id,
                "username": f"user_{user_id[:10]}"
            }).execute()
            print(f"✅ User created: {user_id}")
        except:
            print(f"⚠️ User already exists: {user_id}")

        # Create session
        session_id = str(uuid.uuid4())
        result = supabase.table("sessions").insert({
            "id": session_id,
            "user_id": user_id,
            "start_time": datetime.now(timezone.utc).isoformat(),
            "posts_analyzed": 0,
            "harmful_posts_count": 0
        }).execute()

        print(f"✅ Session created: {session_id}")
        return {"session_id": session_id, "status": "started"}
    except Exception as e:
        print(f"❌ Error starting session: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/analyze/clickbait")
def analyze_clickbait(text: str, user_id: str, session_id: str):
    """Analyze post for clickbait & save to database"""
    try:
        # Placeholder ML - returns fake score
        score = 0.5
        is_harmful = score > 0.6

        # Save to database
        supabase.table("analyzed_posts").insert({
            "id": str(uuid.uuid4()),
            "session_id": session_id,
            "user_id": user_id,
            "post_text": text[:500] if text else "",
            "clickbait_score": score,
            "is_harmful": is_harmful,
            "created_at": datetime.now(timezone.utc).isoformat()
        }).execute()

        print(f"📊 Post analyzed & saved for session {session_id}")
        return {"score": score, "is_harmful": is_harmful}
    except Exception as e:
        print(f"❌ Error analyzing: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/report/weekly")
def get_weekly_report(user_id: str):
    """Get weekly stats for dashboard"""
    try:
        # Get recent sessions
        sessions_result = supabase.table("sessions")\
            .select("*")\
            .eq("user_id", user_id)\
            .order("created_at", desc=True)\
            .limit(7)\
            .execute()

        sessions = sessions_result.data or []

        # Get analyzed posts
        posts_result = supabase.table("analyzed_posts")\
            .select("*")\
            .eq("user_id", user_id)\
            .order("created_at", desc=True)\
            .limit(100)\
            .execute()

        posts = posts_result.data or []
        harmful_posts = [p for p in posts if p.get('is_harmful')]

        # Calculate stats
        total_posts = len(posts)
        harmful_count = len(harmful_posts)

        return {
            "total_posts": total_posts,
            "harmful_content": harmful_count,
            "average_screen_time": 120,
            "addiction_risk": 0.3,
            "sessions_count": len(sessions)
        }
    except Exception as e:
        print(f"❌ Error fetching report: {e}")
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

        return result.data or []
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/sessions/{session_id}/end")
def end_session(session_id: str, screen_time_minutes: int = 0):
    """End session"""
    try:
        result = supabase.table("sessions").update({
            "end_time": datetime.now(timezone.utc).isoformat(),
            "total_screen_time": screen_time_minutes
        }).eq("id", session_id).execute()

        print(f"✅ Session ended: {session_id}")
        return {"status": "ended"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
