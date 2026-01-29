import os
import io
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import StreamingResponse, JSONResponse
from google import genai
from google.genai import types
from PIL import Image

load_dotenv()
app = FastAPI()

GOOGLE_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_ID = "gemini-2.5-flash-image"

client = genai.Client(api_key=GOOGLE_API_KEY)

# ⚡ Thread pool for parallel processing
executor = ThreadPoolExecutor(max_workers=2)

SAFETY_SETTINGS = [
    types.SafetySetting(category="HARM_CATEGORY_HATE_SPEECH", threshold="BLOCK_NONE"),
    types.SafetySetting(category="HARM_CATEGORY_HARASSMENT", threshold="BLOCK_NONE"),
    types.SafetySetting(category="HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold="BLOCK_NONE"),
    types.SafetySetting(category="HARM_CATEGORY_DANGEROUS_CONTENT", threshold="BLOCK_NONE"),
]

# ⚡ Pre-create config (reuse)
CONFIG = types.GenerateContentConfig(
    safety_settings=SAFETY_SETTINGS,
    response_modalities=["IMAGE"],
    temperature=0.3
)

def compress_image(image_bytes: bytes):
    """⚡ Compress image to speed up API processing"""
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode in ('RGBA', 'LA', 'P'):
        bg = Image.new('RGB', img.size, (255, 255, 255))
        if img.mode == 'P':
            img = img.convert('RGBA')
        if img.mode in ('RGBA', 'LA'):
            bg.paste(img, mask=img.split()[-1])
        img = bg
    img.thumbnail((768, 768), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    img.save(output, format='JPEG', quality=75, optimize=True)
    return output.getvalue()

async def edit_teeth_image(image_bytes: bytes):
    try:
        # ⚡ Compress in thread pool
        loop = asyncio.get_event_loop()
        compressed = await loop.run_in_executor(executor, compress_image, image_bytes)
        
        # ⚡ API call in thread pool (non-blocking)
        response = await loop.run_in_executor(
            executor,
            lambda: client.models.generate_content(
                model=MODEL_ID,
                contents=[
                    types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
                    "Whiten and straighten teeth."
                ],
                config=CONFIG
            )
        )
        
        if not response.candidates:
            return "Error: Model returned no results.", "text"
        
        candidate = response.candidates[0]
        
        if candidate.finish_reason == "SAFETY":
            return "Safety Block: The AI considers this sensitive medical content.", "text"
        
        if not candidate.content or not candidate.content.parts:
            return f"Model stopped without output. Reason: {candidate.finish_reason}", "text"
        
        for part in candidate.content.parts:
            if part.inline_data:
                return part.inline_data.data, "image"
            if part.text:
                return part.text, "text"
        
        return "The AI finished but no image was created.", "text"
        
    except Exception as e:
        return f"Backend Error: {str(e)}", "text"

@app.post("/hello")
async def say_hello(image: UploadFile = File(...)):
    image_bytes = await image.read()
    content, content_type = await edit_teeth_image(image_bytes)
    
    if content_type == "image":
        return StreamingResponse(
            io.BytesIO(content), 
            media_type="image/png",
            headers={"X-Response-Type": "image"}
        )
    else:
        return JSONResponse(
            content={"message": content},
            headers={"X-Response-Type": "text"}
        )

# ⚡ Cleanup
@app.on_event("shutdown")
async def shutdown():
    executor.shutdown(wait=False)