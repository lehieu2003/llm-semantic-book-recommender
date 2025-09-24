import os
import uuid
import shutil
import aiofiles
from fastapi import UploadFile
from typing import Optional

from app.core.config import settings

AVATAR_DIR = os.path.join("app", "static", "avatars")
os.makedirs(AVATAR_DIR, exist_ok=True)

# Đảm bảo rằng URL gốc kết thúc không có dấu gạch chéo
BASE_URL = settings.BASE_URL.rstrip("/")

async def save_avatar_file(file: UploadFile) -> Optional[str]:
    """
    Lưu file avatar và trả về đường dẫn URL.
    
    Args:
        file: File đã tải lên
        
    Returns:
        URL của avatar hoặc None nếu có lỗi
    """
    try:
        # Tạo tên file ngẫu nhiên để tránh trùng lặp
        file_ext = os.path.splitext(file.filename)[1] if file.filename else ".jpg"
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join(AVATAR_DIR, unique_filename)
        
        # Lưu file
        async with aiofiles.open(file_path, 'wb') as out_file:
            content = await file.read()
            await out_file.write(content)
            
        # Trả về URL tới file
        return f"{BASE_URL}/static/avatars/{unique_filename}"
    
    except Exception as e:
        print(f"❌ Error saving avatar: {e}")
        return None

async def delete_avatar_file(avatar_url: str) -> bool:
    """
    Xoá file avatar cũ.
    
    Args:
        avatar_url: URL của avatar cần xoá
        
    Returns:
        True nếu xoá thành công, False nếu có lỗi
    """
    try:
        # Trích xuất tên file từ URL
        if not avatar_url or "/static/avatars/" not in avatar_url:
            return False
            
        filename = avatar_url.split("/static/avatars/")[1]
        file_path = os.path.join(AVATAR_DIR, filename)
        
        # Xoá file nếu tồn tại
        if os.path.exists(file_path):
            os.remove(file_path)
        
        return True
    
    except Exception as e:
        print(f"❌ Error deleting avatar: {e}")
        return False
