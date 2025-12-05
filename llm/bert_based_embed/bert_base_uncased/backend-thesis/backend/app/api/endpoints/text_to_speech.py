import os
import re
import hashlib
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs

load_dotenv()

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
if not ELEVENLABS_API_KEY:
    raise RuntimeError("Missing ELEVENLABS_API_KEY")

router = APIRouter()

# Thư mục cache
CACHE_DIR = "tts_cache"
os.makedirs(CACHE_DIR, exist_ok=True)


def clean_tts_text(text: str) -> str:
    """
    Làm sạch text markdown trước khi gửi sang TTS:
    - Bỏ **...**
    - Đổi '*' bullet thành dấu chấm.
    - Gộp nhiều khoảng trắng thành 1.
    """
    # Bỏ **bold**
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)

    # Đổi bullet '*' thành dấu chấm + khoảng trắng
    text = re.sub(r"\s*\*\s*", ". ", text)

    # Fix trường hợp ': .' -> ': '
    text = re.sub(r":\s*\.", ": ", text)

    # Gộp nhiều khoảng trắng / xuống dòng thành 1 space
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def build_cache_path(
    cleaned_text: str,
    voice_id: str,
    model_id: str,
    output_format: str,
) -> str:
    """
    Tạo đường dẫn file cache từ md5(voice_id + model_id + output_format + cleaned_text)
    """
    key = f"{voice_id}|{model_id}|{output_format}|{cleaned_text}"
    cache_key = hashlib.md5(key.encode("utf-8")).hexdigest()
    return os.path.join(CACHE_DIR, f"{cache_key}.mp3")


@router.get("/text-to-speech", summary="Stream TTS using ElevenLabs")
async def tts_endpoint(
    text: str = Query(...),
):
    voice_id = "naAjOQf0wA77rR5xF44r"
    model_id = "eleven_v3"
    output_format = "mp3_44100_128"

    client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

    # 👉 Làm sạch text trước khi gửi sang ElevenLabs
    cleaned_text = clean_tts_text(text)
    print("Cleaned TTS text:", cleaned_text)

    # 👉 Tạo đường dẫn cache
    cache_path = build_cache_path(
        cleaned_text=cleaned_text,
        voice_id=voice_id,
        model_id=model_id,
        output_format=output_format,
    )

    # ---------- 1) Cache HIT: đọc audio từ file cache ----------
    if os.path.exists(cache_path):
        print(f"TTS cache HIT: {cache_path}")

        async def cached_audio_generator():
            with open(cache_path, "rb") as f:
                while True:
                    chunk = f.read(8192)
                    if not chunk:
                        break
                    yield chunk

        return StreamingResponse(
            cached_audio_generator(),
            media_type="audio/mpeg",
            headers={"X-TTS-Cache": "HIT"},
        )

    # ---------- 2) Cache MISS: gọi ElevenLabs và ghi cache ----------
    print(f"TTS cache MISS, calling ElevenLabs: {cache_path}")

    try:
        stream = client.text_to_speech.stream(
            text=cleaned_text,
            voice_id=voice_id,
            model_id=model_id,
            output_format=output_format,
        )

        async def audio_generator():
            # Ghi cache đồng thời khi stream
            with open(cache_path, "wb") as f:
                try:
                    for chunk in stream:  # chunk là bytes
                        if not chunk:
                            continue
                        f.write(chunk)
                        # nếu muốn chắc chắn ghi ra đĩa ngay thì flush:
                        # f.flush()
                        print(f"Streaming chunk of size: {len(chunk)} bytes")
                        yield chunk
                except Exception as write_err:
                    # Nếu có lỗi khi ghi / stream, xóa file cache hỏng (nếu có)
                    if os.path.exists(cache_path):
                        os.remove(cache_path)
                    print("Error while streaming/writing cache:", write_err)
                    raise

        return StreamingResponse(
            audio_generator(),
            media_type="audio/mpeg",
            headers={"X-TTS-Cache": "MISS"},
        )

    except Exception as e:
        # Nếu lỗi trong lúc gọi ElevenLabs: bảo đảm không giữ file cache rỗng
        if os.path.exists(cache_path) and os.path.getsize(cache_path) == 0:
            os.remove(cache_path)

        raise HTTPException(
            status_code=500,
            detail=f"ElevenLabs Streaming Error: {str(e)}",
        )
