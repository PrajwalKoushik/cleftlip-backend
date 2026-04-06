import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os

async def test_connection():
    """Test MongoDB connection"""
    MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    DATABASE_NAME = "cleft_lip_db"
    
    print(f"🔍 Testing connection to: {MONGODB_URL}")
    print(f"🔍 Database: {DATABASE_NAME}")
    
    try:
        # Create client
        client = AsyncIOMotorClient(
            MONGODB_URL,
            serverSelectionTimeoutMS=5000
        )
        
        # Test connection
        await client.admin.command('ping')
        print("✅ MongoDB connection successful!")
        
        # Get database
        db = client[DATABASE_NAME]
        
        # List collections
        collections = await db.list_collection_names()
        print(f"✅ Collections: {collections}")
        
        # Count users
        user_count = await db.users.count_documents({})
        print(f"✅ Total users: {user_count}")
        
        # List all users (without passwords)
        users = await db.users.find({}, {"hashed_password": 0}).to_list(100)
        print(f"\n📋 Users in database:")
        for user in users:
            print(f"  - {user.get('email')} ({user.get('full_name')})")
            print(f"    Created: {user.get('created_at')}")
            print(f"    Predictions: {len(user.get('predictions', []))}")
        
        # Close connection
        client.close()
        print("\n✅ Test complete!")
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_connection())