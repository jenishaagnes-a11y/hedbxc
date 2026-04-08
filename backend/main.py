from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import logging

try:
    from ml_pipeline import get_detector
except ImportError:
    get_detector = None

app = FastAPI(title="TruthLens ML API", description="Deepfake Detection Backend")
logging.basicConfig(level=logging.INFO)

# Important: Allow extension to make requests here
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

class DetectionRequest(BaseModel):
    url: str
    mediaType: str

@app.on_event("startup")
async def load_model():
    logging.info("Loading model on startup...")
    if get_detector:
        get_detector()

@app.post("/detect")
async def detect_media(req: DetectionRequest):
    if req.mediaType not in ["image", "video"]:
        raise HTTPException(status_code=400, detail="mediaType must be image or video")
    
    if not req.url:
        raise HTTPException(status_code=400, detail="URL is empty")
        
    if not get_detector:
        return {"verdict": "suspicious", "confidence": 0, "reasons": ["Backend model offline"]}
        
    detector = get_detector()
    result = await detector.predict(req.url)
    return result

@app.get("/")
def health_check():
    return {"status": "ok", "message": "TruthLens ML backend is running"}
