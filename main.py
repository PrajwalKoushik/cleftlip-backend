from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uvicorn
from predictor import ImagePredictor
from auth import (
    UserCreate, UserLogin, Token, 
    verify_password, get_password_hash, 
    create_access_token, verify_token
)
from database import (
    connect_to_mongo, close_mongo_connection, get_database,
    get_user_by_email, create_user, save_prediction,
    get_user_predictions, get_user_stats, verify_database_connection
)
from datetime import timedelta
import os
from pathlib import Path
import traceback

# Initialize FastAPI app
app = FastAPI(
    title="Cleft Lip Prediction API",
    description="API for predicting cleft lip from ultrasound images with user authentication",
    version="2.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup and Shutdown Events
@app.on_event("startup")
async def startup_db_client():
    print("🚀 Starting up application...")
    try:
        await connect_to_mongo()
        await verify_database_connection()
        print("✅ Application startup complete")
    except Exception as e:
        print(f"❌ Startup error: {e}")
        traceback.print_exc()


@app.on_event("shutdown")
async def shutdown_db_client():
    print("👋 Shutting down application...")
    await close_mongo_connection()


# Initialize the ML predictor
MODEL_PATH = Path(__file__).parent.parent / "ML" / "cleft_lip_model_best.pth"
if not MODEL_PATH.exists():
    MODEL_PATH = Path(__file__).parent.parent / "ML" / "cleft_lip_model_final.pth"

try:
    predictor = ImagePredictor(str(MODEL_PATH))
    print(f"✅ Model loaded successfully from {MODEL_PATH}")
except Exception as e:
    print(f"❌ Error loading model: {e}")
    predictor = None


# Response Models
class PredictionResponse(BaseModel):
    predicted_class: str
    confidence: float
    is_ultrasound: bool
    message: Optional[str] = None
    saved: bool = False


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    database_connected: bool


class UserResponse(BaseModel):
    email: str
    full_name: str
    created_at: str
    is_active: bool


# ============================================
# HEALTH ENDPOINTS
# ============================================

@app.get("/", tags=["Health"])
async def root():
    """Root endpoint"""
    return {
        "message": "Cleft Lip Prediction API v2.0",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Check API health"""
    try:
        db = get_database()
        db_connected = db is not None
    except:
        db_connected = False
    
    return HealthResponse(
        status="healthy" if (predictor and db_connected) else "degraded",
        model_loaded=predictor is not None,
        database_connected=db_connected
    )


# ============================================
# AUTHENTICATION ENDPOINTS
# ============================================

@app.post("/api/auth/signup", response_model=Token, tags=["Authentication"])
async def signup(user: UserCreate):
    """Register a new user"""
    try:
        print(f"\n{'='*60}")
        print(f"📝 SIGNUP REQUEST")
        print(f"{'='*60}")
        print(f"Email: {user.email}")
        print(f"Full Name: {user.full_name}")
        print(f"Password Length: {len(user.password)}")
        
        # Check if user already exists
        existing_user = await get_user_by_email(user.email)
        if existing_user:
            print(f"❌ User already exists: {user.email}")
            raise HTTPException(
                status_code=400,
                detail="Email already registered"
            )
        
        # Hash password
        print(f"🔐 Hashing password...")
        hashed_password = get_password_hash(user.password)
        print(f"✅ Password hashed successfully (length: {len(hashed_password)})")
        
        # Create user
        print(f"💾 Creating user in database...")
        new_user = await create_user(
            email=user.email,
            hashed_password=hashed_password,
            full_name=user.full_name
        )
        
        print(f"✅ User created successfully: {user.email}")
        print(f"User ID: {new_user.get('_id', 'N/A')}")
        
        # Create access token
        print(f"🎟️ Creating access token...")
        access_token = create_access_token(
            data={"sub": user.email},
            expires_delta=timedelta(days=7)
        )
        print(f"✅ Token created successfully")
        
        response = Token(
            access_token=access_token,
            token_type="bearer",
            user={
                "email": new_user["email"],
                "full_name": new_user["full_name"],
                "created_at": new_user["created_at"].isoformat()
            }
        )
        
        print(f"✅ Signup complete for: {user.email}")
        print(f"{'='*60}\n")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Signup error: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Signup failed: {str(e)}"
        )


@app.post("/api/auth/login", response_model=Token, tags=["Authentication"])
async def login(credentials: UserLogin):
    """Login user"""
    try:
        print(f"\n{'='*60}")
        print(f"🔐 LOGIN REQUEST")
        print(f"{'='*60}")
        print(f"Email: {credentials.email}")
        print(f"Password Length: {len(credentials.password)}")
        
        # Get user from database
        print(f"🔍 Looking up user in database...")
        user = await get_user_by_email(credentials.email)
        
        if not user:
            print(f"❌ User not found: {credentials.email}")
            raise HTTPException(
                status_code=401,
                detail="Incorrect email or password"
            )
        
        print(f"✅ User found: {credentials.email}")
        print(f"User ID: {user.get('_id', 'N/A')}")
        print(f"Stored hash length: {len(user.get('hashed_password', ''))}")
        
        # Verify password
        print(f"🔑 Verifying password...")
        password_valid = verify_password(credentials.password, user["hashed_password"])
        
        if not password_valid:
            print(f"❌ Invalid password for: {credentials.email}")
            print(f"Password verification failed!")
            raise HTTPException(
                status_code=401,
                detail="Incorrect email or password"
            )
        
        print(f"✅ Password verified successfully")
        
        # Create access token
        print(f"🎟️ Creating access token...")
        access_token = create_access_token(
            data={"sub": user["email"]},
            expires_delta=timedelta(days=7)
        )
        print(f"✅ Token created successfully")
        
        response = Token(
            access_token=access_token,
            token_type="bearer",
            user={
                "email": user["email"],
                "full_name": user["full_name"],
                "created_at": user["created_at"].isoformat()
            }
        )
        
        print(f"✅ Login successful for: {credentials.email}")
        print(f"{'='*60}\n")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Login error: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Login failed: {str(e)}"
        )


@app.get("/api/auth/me", response_model=UserResponse, tags=["Authentication"])
async def get_current_user(email: str = Depends(verify_token)):
    """Get current logged-in user"""
    try:
        print(f"👤 Getting user info for: {email}")
        user = await get_user_by_email(email)
        
        if not user:
            print(f"❌ User not found: {email}")
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )
        
        print(f"✅ User info retrieved: {email}")
        return UserResponse(
            email=user["email"],
            full_name=user["full_name"],
            created_at=user["created_at"].isoformat(),
            is_active=user.get("is_active", True)
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Get user error: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get user: {str(e)}"
        )


# ============================================
# PREDICTION ENDPOINTS
# ============================================

@app.post("/api/predict", response_model=PredictionResponse, tags=["Prediction"])
async def predict_cleft_lip(
    file: UploadFile = File(...),
    email: str = Depends(verify_token)
):
    """
    Predict cleft lip from ultrasound image (Authenticated)
    """
    print(f"\n🔬 Prediction request from: {email}")
    
    # Check if model is loaded
    if predictor is None:
        print(f"❌ Model not loaded")
        raise HTTPException(
            status_code=503,
            detail="Model not loaded. Please check server logs."
        )
    
    # Validate file type
    if not file.content_type.startswith("image/"):
        print(f"❌ Invalid file type: {file.content_type}")
        raise HTTPException(
            status_code=400,
            detail="File must be an image (jpg, jpeg, png)"
        )
    
    try:
        # Read image file
        print(f"📁 Reading image file: {file.filename}")
        image_bytes = await file.read()
        print(f"✅ Image read successfully ({len(image_bytes)} bytes)")
        
        # Make prediction
        print(f"🤖 Making prediction...")
        result = predictor.predict(image_bytes)
        print(f"✅ Prediction complete: {result['predicted_class']} ({result['confidence']:.2f}%)")
        
        # Determine outcome
        if not result.get("predicted_class") or result["predicted_class"] == "not_ultrasound":
            outcome = "Invalid Image"
            message = "Please upload a valid ultrasound image."
            is_ultrasound = False
        elif result["predicted_class"] == "cleft":
            outcome = "Likely"
            message = "The model detected indicators of cleft lip. Please consult a healthcare professional."
            is_ultrasound = True
        else:
            outcome = "Unlikely"
            message = "No clear indicators detected. Consult healthcare professional for comprehensive care."
            is_ultrasound = True
        
        # Prepare response
        response_data = {
            "predicted_class": result["predicted_class"],
            "confidence": result["confidence"],
            "is_ultrasound": is_ultrasound,
            "message": message,
            "outcome": outcome
        }
        
        # Save prediction to user history
        print(f"💾 Saving prediction to history...")
        saved = await save_prediction(email, response_data)
        print(f"{'✅' if saved else '⚠️'} Prediction {'saved' if saved else 'not saved'}")
        
        print(f"✅ Prediction request complete\n")
        
        return PredictionResponse(
            predicted_class=result["predicted_class"],
            confidence=result["confidence"],
            is_ultrasound=is_ultrasound,
            message=message,
            saved=saved
        )
        
    except Exception as e:
        print(f"❌ Prediction error: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Prediction error: {str(e)}"
        )


@app.get("/api/predictions/history", tags=["Prediction"])
async def get_prediction_history(email: str = Depends(verify_token)):
    """Get user's prediction history"""
    try:
        print(f"📜 Getting prediction history for: {email}")
        predictions = await get_user_predictions(email)
        print(f"✅ Retrieved {len(predictions)} predictions")
        return {"predictions": predictions, "total": len(predictions)}
    except Exception as e:
        print(f"❌ History error: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get history: {str(e)}"
        )


@app.get("/api/predictions/stats", tags=["Prediction"])
async def get_prediction_stats(email: str = Depends(verify_token)):
    """Get user's prediction statistics"""
    try:
        print(f"📊 Getting prediction stats for: {email}")
        stats = await get_user_stats(email)
        print(f"✅ Stats retrieved successfully")
        return stats
    except Exception as e:
        print(f"❌ Stats error: {e}")
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get stats: {str(e)}"
        )


# ============================================
# DEBUG ENDPOINTS
# ============================================

@app.get("/api/debug/users", tags=["Debug"])
async def debug_users():
    """Debug endpoint to check users in database"""
    try:
        db = get_database()
        users = await db.users.find({}, {"hashed_password": 0}).to_list(100)
        for user in users:
            user["_id"] = str(user["_id"])
            if "created_at" in user:
                user["created_at"] = user["created_at"].isoformat()
        return {"users": users, "count": len(users)}
    except Exception as e:
        print(f"❌ Debug users error: {e}")
        traceback.print_exc()
        return {"error": str(e)}


@app.post("/api/debug/test-password", tags=["Debug"])
async def test_password(email: str, password: str):
    """Debug endpoint to test password verification"""
    try:
        print(f"\n{'='*60}")
        print(f"🧪 PASSWORD TEST")
        print(f"{'='*60}")
        
        user = await get_user_by_email(email)
        if not user:
            return {"error": "User not found"}
        
        print(f"User: {email}")
        print(f"Password provided: {password}")
        print(f"Password length: {len(password)}")
        print(f"Stored hash: {user['hashed_password'][:50]}...")
        
        result = verify_password(password, user["hashed_password"])
        
        print(f"Verification result: {result}")
        print(f"{'='*60}\n")
        
        return {
            "email": email,
            "password_length": len(password),
            "hash_length": len(user["hashed_password"]),
            "verification_result": result
        }
    except Exception as e:
        print(f"❌ Test password error: {e}")
        traceback.print_exc()
        return {"error": str(e)}


@app.get("/api/debug/db-status", tags=["Debug"])
async def debug_db_status():
    """Check database connection status"""
    try:
        db = get_database()
        if db is None:
            return {"status": "disconnected", "error": "Database not connected"}
        
        # Try to ping the database
        await db.command("ping")
        
        # Get collection stats
        users_count = await db.users.count_documents({})
        predictions_count = await db.predictions.count_documents({})
        
        return {
            "status": "connected",
            "database": db.name,
            "users_count": users_count,
            "predictions_count": predictions_count
        }
    except Exception as e:
        print(f"❌ DB status error: {e}")
        traceback.print_exc()
        return {"status": "error", "error": str(e)}


# Run the app
if __name__ == "__main__":
    print("\n" + "="*60)
    print("🚀 STARTING CLEFT LIP PREDICTION API")
    print("="*60)
    print(f"📍 Host: 0.0.0.0")
    print(f"🔌 Port: 8000")
    print(f"📚 Docs: http://localhost:8000/docs")
    print("="*60 + "\n")
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )