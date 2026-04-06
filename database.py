from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ConnectionFailure, DuplicateKeyError
from datetime import datetime
from typing import Optional, Dict, List
import os
from dotenv import load_dotenv
import traceback

# IMPORTANT: Load environment variables from .env file
load_dotenv()

# MongoDB Configuration
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DATABASE_NAME = "cleft_lip_db"

# Global MongoDB client
client: Optional[AsyncIOMotorClient] = None
database = None


async def connect_to_mongo():
    """Connect to MongoDB"""
    global client, database
    try:
        print(f"\n{'='*60}")
        print(f"🔌 Connecting to MongoDB...")
        print(f"{'='*60}")
        print(f"📍 URL: {MONGODB_URL}")
        print(f"📁 Database: {DATABASE_NAME}")
        
        client = AsyncIOMotorClient(
            MONGODB_URL,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=10000
        )
        
        # Test connection
        await client.admin.command('ping')
        database = client[DATABASE_NAME]
        
        # Create indexes for better performance
        try:
            await database.users.create_index("email", unique=True)
            print(f"✅ Created unique index on users.email")
        except Exception as e:
            print(f"⚠️ Index already exists or couldn't be created: {e}")
        
        print(f"✅ Connected to MongoDB successfully")
        print(f"{'='*60}\n")
        return database
        
    except ConnectionFailure as e:
        print(f"❌ Failed to connect to MongoDB: {e}")
        print(f"⚠️ Please ensure MongoDB is running:")
        print(f"   sudo systemctl start mongodb")
        print(f"   OR")
        print(f"   mongod --dbpath /path/to/data")
        raise
    except Exception as e:
        print(f"❌ Error connecting to MongoDB: {e}")
        traceback.print_exc()
        raise


async def close_mongo_connection():
    """Close MongoDB connection"""
    global client
    if client:
        client.close()
        print("✅ MongoDB connection closed")


def get_database():
    """Get database instance"""
    global database
    if database is None:
        raise RuntimeError("Database not connected. Call connect_to_mongo() first.")
    return database


async def verify_database_connection():
    """Verify database connection and collections"""
    try:
        db = get_database()
        
        # Test ping
        await db.command('ping')
        
        # Get collections
        collections = await db.list_collection_names()
        print(f"✅ Available collections: {collections}")
        
        # Count users
        user_count = await db.users.count_documents({})
        print(f"✅ Total users in database: {user_count}")
        
        return True
    except Exception as e:
        print(f"❌ Database verification failed: {e}")
        traceback.print_exc()
        return False


# ============================================
# USER OPERATIONS
# ============================================

async def get_user_by_email(email: str) -> Optional[Dict]:
    """Get user from database by email"""
    try:
        db = get_database()
        
        # Normalize email
        normalized_email = email.lower().strip()
        
        print(f"🔍 Looking for user: {normalized_email}")
        user = await db.users.find_one({"email": normalized_email})
        
        if user:
            print(f"✅ User found: {normalized_email}")
            # Keep ObjectId as is for internal use, convert only when needed
            return user
        else:
            print(f"❌ User not found: {normalized_email}")
            return None
            
    except Exception as e:
        print(f"❌ Error getting user by email: {e}")
        traceback.print_exc()
        return None


async def create_user(email: str, hashed_password: str, full_name: str) -> Dict:
    """Create new user in database"""
    try:
        db = get_database()
        
        # Normalize email
        normalized_email = email.lower().strip()
        
        print(f"📝 Creating user: {normalized_email}")
        
        # Check if user already exists (double-check)
        existing = await db.users.find_one({"email": normalized_email})
        if existing:
            print(f"⚠️ User already exists: {normalized_email}")
            raise ValueError(f"User with email {normalized_email} already exists")
        
        # Create user document
        user_doc = {
            "email": normalized_email,
            "hashed_password": hashed_password,
            "full_name": full_name.strip(),
            "created_at": datetime.utcnow(),
            "is_active": True,
            "predictions": []
        }
        
        # Insert into database
        result = await db.users.insert_one(user_doc)
        user_doc["_id"] = result.inserted_id
        
        print(f"✅ User created successfully: {normalized_email}")
        print(f"   User ID: {result.inserted_id}")
        
        return user_doc
        
    except DuplicateKeyError:
        print(f"❌ Duplicate email: {email}")
        raise ValueError(f"User with email {email} already exists")
    except Exception as e:
        print(f"❌ Error creating user: {e}")
        traceback.print_exc()
        raise


async def update_user(email: str, update_data: Dict) -> bool:
    """Update user data"""
    try:
        db = get_database()
        
        normalized_email = email.lower().strip()
        
        result = await db.users.update_one(
            {"email": normalized_email},
            {"$set": update_data}
        )
        
        return result.modified_count > 0
        
    except Exception as e:
        print(f"❌ Error updating user: {e}")
        traceback.print_exc()
        return False


# ============================================
# PREDICTION OPERATIONS
# ============================================

async def save_prediction(email: str, prediction_data: Dict) -> bool:
    """Save prediction result to user's history"""
    try:
        db = get_database()
        
        normalized_email = email.lower().strip()
        
        # Create prediction record with timestamp
        prediction_record = {
            "timestamp": datetime.utcnow(),
            "predicted_class": prediction_data.get("predicted_class"),
            "confidence": prediction_data.get("confidence"),
            "is_ultrasound": prediction_data.get("is_ultrasound"),
            "outcome": prediction_data.get("outcome"),
            "message": prediction_data.get("message")
        }
        
        # Add to user's predictions array
        result = await db.users.update_one(
            {"email": normalized_email},
            {"$push": {"predictions": prediction_record}}
        )
        
        if result.modified_count > 0:
            print(f"✅ Prediction saved for user: {normalized_email}")
            return True
        else:
            print(f"⚠️ Prediction not saved (user might not exist): {normalized_email}")
            return False
        
    except Exception as e:
        print(f"❌ Error saving prediction: {e}")
        traceback.print_exc()
        return False


async def get_user_predictions(email: str, limit: int = 50) -> List[Dict]:
    """Get user's prediction history"""
    try:
        db = get_database()
        
        normalized_email = email.lower().strip()
        
        # Get user with predictions
        user = await db.users.find_one(
            {"email": normalized_email}, 
            {"predictions": 1}
        )
        
        if user and "predictions" in user:
            predictions = user["predictions"]
            
            # Sort by timestamp (newest first) and limit
            predictions = sorted(
                predictions, 
                key=lambda x: x.get("timestamp", datetime.min),
                reverse=True
            )[:limit]
            
            # Convert timestamps to ISO format for JSON serialization
            for pred in predictions:
                if "timestamp" in pred and isinstance(pred["timestamp"], datetime):
                    pred["timestamp"] = pred["timestamp"].isoformat()
            
            print(f"✅ Retrieved {len(predictions)} predictions for {normalized_email}")
            return predictions
        
        print(f"ℹ️ No predictions found for {normalized_email}")
        return []
        
    except Exception as e:
        print(f"❌ Error getting predictions: {e}")
        traceback.print_exc()
        return []


async def get_user_stats(email: str) -> Dict:
    """Get user statistics"""
    try:
        db = get_database()
        
        normalized_email = email.lower().strip()
        
        user = await db.users.find_one({"email": normalized_email})
        
        if not user:
            print(f"⚠️ User not found for stats: {normalized_email}")
            return {}
        
        predictions = user.get("predictions", [])
        total_predictions = len(predictions)
        
        # Count by predicted class
        cleft_predictions = sum(
            1 for p in predictions 
            if p.get("predicted_class") == "cleft"
        )
        normal_predictions = sum(
            1 for p in predictions 
            if p.get("predicted_class") == "normal"
        )
        invalid_predictions = sum(
            1 for p in predictions 
            if not p.get("is_ultrasound", True)
        )
        
        # Calculate average confidence
        confidences = [p.get("confidence", 0) for p in predictions if p.get("confidence")]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        stats = {
            "total_predictions": total_predictions,
            "cleft_detected": cleft_predictions,
            "normal_scans": normal_predictions,
            "invalid_images": invalid_predictions,
            "average_confidence": round(avg_confidence, 2),
            "member_since": user.get("created_at").isoformat() if user.get("created_at") else None
        }
        
        print(f"✅ Stats retrieved for {normalized_email}: {total_predictions} predictions")
        return stats
        
    except Exception as e:
        print(f"❌ Error getting stats: {e}")
        traceback.print_exc()
        return {}


async def delete_user(email: str) -> bool:
    """Delete a user"""
    try:
        db = get_database()
        
        normalized_email = email.lower().strip()
        
        result = await db.users.delete_one({"email": normalized_email})
        
        if result.deleted_count > 0:
            print(f"✅ User deleted: {normalized_email}")
            return True
        else:
            print(f"⚠️ User not found for deletion: {normalized_email}")
            return False
        
    except Exception as e:
        print(f"❌ Error deleting user: {e}")
        traceback.print_exc()
        return False


# ============================================
# DEBUG/ADMIN OPERATIONS
# ============================================

async def list_all_users(include_passwords: bool = False) -> List[Dict]:
    """List all users (for debugging)"""
    try:
        db = get_database()
        
        projection = {"hashed_password": 0} if not include_passwords else {}
        
        users = await db.users.find({}, projection).to_list(length=100)
        
        # Convert ObjectId and datetime to strings
        for user in users:
            user["_id"] = str(user["_id"])
            if "created_at" in user and isinstance(user["created_at"], datetime):
                user["created_at"] = user["created_at"].isoformat()
            
            # Convert prediction timestamps
            if "predictions" in user:
                for pred in user["predictions"]:
                    if "timestamp" in pred and isinstance(pred["timestamp"], datetime):
                        pred["timestamp"] = pred["timestamp"].isoformat()
        
        return users
        
    except Exception as e:
        print(f"❌ Error listing users: {e}")
        traceback.print_exc()
        return []


async def clear_all_data():
    """Clear all data from database (USE WITH CAUTION!)"""
    try:
        db = get_database()
        
        print("⚠️ WARNING: Clearing all data...")
        
        await db.users.delete_many({})
        
        print("✅ All data cleared")
        return True
        
    except Exception as e:
        print(f"❌ Error clearing data: {e}")
        traceback.print_exc()
        return False


# ============================================
# TESTING
# ============================================

if __name__ == "__main__":
    import asyncio
    
    async def test_database():
        """Test database operations"""
        print("\n" + "="*60)
        print("🧪 TESTING DATABASE CONNECTION")
        print("="*60)
        
        try:
            # Connect
            await connect_to_mongo()
            
            # Verify connection
            await verify_database_connection()
            
            # List all users
            print(f"\n📋 Listing all users...")
            users = await list_all_users()
            print(f"Found {len(users)} users:")
            for user in users:
                print(f"  - {user['email']} ({user['full_name']})")
            
            print(f"\n✅ Database test complete!")
            
        except Exception as e:
            print(f"\n❌ Database test failed: {e}")
            traceback.print_exc()
        
        finally:
            await close_mongo_connection()
        
        print("="*60 + "\n")
    
    # Run test
    asyncio.run(test_database())