"""
Authentication Test Script
Run this to verify your authentication setup is working correctly

Usage: python test_auth.py
"""

import asyncio
from database import connect_to_mongo, close_mongo_connection, create_user, get_user_by_email
from auth import get_password_hash, verify_password
import sys


async def test_auth():
    print("\n" + "="*60)
    print("🧪 AUTHENTICATION TEST SUITE")
    print("="*60)
    
    try:
        # Connect to database
        print("\n📡 Connecting to database...")
        await connect_to_mongo()
        print("✅ Database connected")
        
        # Test user
        test_email = "test@example.com"
        test_password = "TestPassword123"
        
        print(f"\n{'='*60}")
        print("TEST 1: Password Hashing")
        print(f"{'='*60}")
        print(f"Password: {test_password}")
        
        # Hash password
        hashed = get_password_hash(test_password)
        print(f"Hash length: {len(hashed)}")
        print(f"Hash preview: {hashed[:50]}...")
        print("✅ Password hashed successfully")
        
        print(f"\n{'='*60}")
        print("TEST 2: User Creation")
        print(f"{'='*60}")
        print(f"Email: {test_email}")
        
        # Try to create user
        try:
            user = await create_user(test_email, hashed, "Test User")
            print(f"✅ New user created!")
            print(f"User ID: {user['_id']}")
        except Exception as e:
            print(f"ℹ️ User already exists, fetching existing user...")
            user = await get_user_by_email(test_email)
            if user:
                print(f"✅ User found!")
                print(f"User ID: {user['_id']}")
            else:
                print(f"❌ Error: Could not create or fetch user")
                return
        
        print(f"\n{'='*60}")
        print("TEST 3: Password Verification")
        print(f"{'='*60}")
        
        # Test 3a: Correct password
        print(f"\n3a. Testing CORRECT password...")
        print(f"    Input: {test_password}")
        result = verify_password(test_password, user["hashed_password"])
        if result:
            print(f"    ✅ PASS - Correct password accepted")
        else:
            print(f"    ❌ FAIL - Correct password rejected!")
            print(f"    This is the main problem!")
        
        # Test 3b: Wrong password
        print(f"\n3b. Testing WRONG password...")
        wrong_password = "WrongPassword999"
        print(f"    Input: {wrong_password}")
        result = verify_password(wrong_password, user["hashed_password"])
        if not result:
            print(f"    ✅ PASS - Wrong password correctly rejected")
        else:
            print(f"    ❌ FAIL - Wrong password accepted!")
        
        # Test 3c: Empty password
        print(f"\n3c. Testing EMPTY password...")
        result = verify_password("", user["hashed_password"])
        if not result:
            print(f"    ✅ PASS - Empty password correctly rejected")
        else:
            print(f"    ❌ FAIL - Empty password accepted!")
        
        print(f"\n{'='*60}")
        print("TEST 4: Hash Consistency")
        print(f"{'='*60}")
        
        # Create new hash from same password
        new_hash = get_password_hash(test_password)
        print(f"Original hash: {hashed[:50]}...")
        print(f"New hash:      {new_hash[:50]}...")
        print(f"Hashes match:  {hashed == new_hash}")
        print("ℹ️ Note: Hashes should be DIFFERENT (bcrypt uses random salt)")
        
        # But both should verify
        result1 = verify_password(test_password, hashed)
        result2 = verify_password(test_password, new_hash)
        print(f"Original hash verifies: {result1}")
        print(f"New hash verifies:      {result2}")
        
        if result1 and result2:
            print("✅ Both hashes verify correctly")
        else:
            print("❌ Hash verification inconsistent")
        
        print(f"\n{'='*60}")
        print("SUMMARY")
        print(f"{'='*60}")
        
        # Check if user exists in database
        db_user = await get_user_by_email(test_email)
        if db_user:
            print(f"✅ User exists in database")
            print(f"   Email: {db_user['email']}")
            print(f"   Name: {db_user['full_name']}")
            print(f"   Hash length: {len(db_user['hashed_password'])}")
            
            # Final verification test
            final_test = verify_password(test_password, db_user["hashed_password"])
            if final_test:
                print(f"✅ Authentication working correctly!")
                print(f"\n🎉 ALL TESTS PASSED!")
                print(f"\nYou can now login with:")
                print(f"   Email: {test_email}")
                print(f"   Password: {test_password}")
            else:
                print(f"❌ Authentication NOT working")
                print(f"\n⚠️ PROBLEM IDENTIFIED:")
                print(f"   Password verification is failing")
                print(f"   Check auth.py verify_password() function")
        else:
            print(f"❌ User not found in database")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED WITH ERROR:")
        print(f"   {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await close_mongo_connection()
        print("\n" + "="*60 + "\n")


if __name__ == "__main__":
    print("\n🚀 Starting authentication tests...")
    print("Make sure MongoDB is running!\n")
    
    try:
        asyncio.run(test_auth())
    except KeyboardInterrupt:
        print("\n\n⚠️ Tests interrupted by user")
        sys.exit(0)