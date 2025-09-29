import os
import sys
import random
import string
from faker import Faker
from dotenv import load_dotenv

# Add parent directory to sys.path
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

# Import user functions
from create_user import register_user

# Initialize faker
fake = Faker()

def generate_password(length=10):
    """Generate a random password."""
    chars = string.ascii_letters + string.digits + "!@#$%^&*()"
    return ''.join(random.choice(chars) for _ in range(length))

def generate_fake_users(num_users=50):
    """Generate fake users for testing."""
    print(f"🚀 Đang tạo {num_users} người dùng giả...")
    
    # Track successful creations
    successful = 0
    failed = 0
    
    # Generate fake users
    for i in range(num_users):
        # Generate user data
        first_name = fake.first_name()
        last_name = fake.last_name()
        username = f"{first_name.lower()}_{last_name.lower()}_{random.randint(1, 999)}"
        email = f"{username}@example.com"
        password = generate_password(random.randint(8, 12))
        full_name = f"{first_name} {last_name}"
        
        # Register user
        result = register_user(
            username=username,
            email=email,
            password=password,
            full_name=full_name,
            role='user'
        )
        
        # Check result
        if result["success"]:
            successful += 1
            if i % 5 == 0:  # Print status every 5 users
                print(f"✅ Đã tạo {i+1}/{num_users} người dùng: {username}")
        else:
            failed += 1
            print(f"❌ Không thể tạo người dùng {username}: {result['message']}")
    
    print(f"\n✅ Hoàn thành! Đã tạo thành công {successful} người dùng, thất bại {failed} người dùng.")

if __name__ == "__main__":
    # Load environment variables
    load_dotenv()
    
    # Get number of users to generate from command line or use default
    num_users = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    
    # Generate fake users
    generate_fake_users(num_users)
    
    print("\n💡 Tiếp theo, bạn có thể tạo đánh giá giả cho những người dùng này:")
    print("python db/generate_fake_ratings.py")