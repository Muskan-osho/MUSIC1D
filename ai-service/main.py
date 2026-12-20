from pathlib import Path
import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Music1D AI Service")

# Enable CORS for React Frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins for local dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent

@app.get("/")
def home():
    return {
        "message": "Music1D AI Service is running",
        "status": "success"
    }

@app.get("/health")
def health():
    return {
        "status": "healthy"
    }

@app.get("/api/karaoke")
def get_karaoke():
    """
    Serves transliterated karaoke lyrics if available,
    otherwise falls back to raw lyrics.
    """
    # Check for transliterated lyrics file first
    transliterated_path = BASE_DIR / "lyrics_transliterated.json"
    fallback_path = BASE_DIR / "lyrics.json"
    
    target_path = transliterated_path if transliterated_path.exists() else fallback_path
    
    if not target_path.exists():
        raise HTTPException(
            status_code=404, 
            detail="No karaoke lyrics file found. Please run the transcription/transliteration pipeline."
        )
        
    try:
        with open(target_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error reading karaoke data: {str(e)}"
        )