import os
import re
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from elevenlabs.client import ElevenLabs

load_dotenv()

ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
if not ELEVENLABS_API_KEY:
    raise RuntimeError("Missing ELEVENLABS_API_KEY")

router = APIRouter()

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


@router.get("/text-to-speech", summary="Stream TTS using ElevenLabs")
async def tts_endpoint(
    text: str = Query(...),
):
    voice_id = "naAjOQf0wA77rR5xF44r"
    client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

    # 👉 Làm sạch text trước khi gửi sang ElevenLabs
    cleaned_text = clean_tts_text(text)
    print("Cleaned TTS text:", cleaned_text)

    try:
        # Lấy stream iterator từ ElevenLabs
        stream = client.text_to_speech.stream(
            text=cleaned_text,
            voice_id=voice_id,
            model_id="eleven_v3",
            output_format="mp3_44100_128",
        )

        # ElevenLabs stream là sync iterator → wrap thành async generator
        async def audio_generator():
            for chunk in stream:   # chunk là bytes
                print(f"Streaming chunk of size: {len(chunk)} bytes")
                yield chunk

        return StreamingResponse(
            audio_generator(),
            media_type="audio/mpeg"
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"ElevenLabs Streaming Error: {str(e)}",
        )
