import io
import requests
from PIL import Image
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(title="Image Compressor Service")

# Define the input data structure
class ImageURL(BaseModel):
    url: str
    target_kb: int = 80  # Default to 80 KB
    max_resolution: int = 800 # Max dimension (width or height) for initial resize

# --- Compression Logic ---
def compress_image(image_bytes, target_kb, max_res):
    img = Image.open(io.BytesIO(image_bytes))
    
    # 1. Resize to limit resolution (significantly reduces size)
    # Maintain aspect ratio
    width, height = img.size
    if max(width, height) > max_res:
        ratio = max_res / max(width, height)
        new_width = int(width * ratio)
        new_height = int(height * ratio)
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    # 2. Iteratively adjust JPEG quality to hit the target file size
    quality = 90
    buffer = io.BytesIO()
    
    # Try an aggressive quality (e.g., 50) first
    img.save(buffer, format='JPEG', quality=50, optimize=True)
    
    # If the file is still too big, try a lower quality setting
    if buffer.tell() > (target_kb * 1024):
        quality = 20 # Drop to a very low quality
        buffer.seek(0)
        buffer.truncate(0)
        img.save(buffer, format='JPEG', quality=quality, optimize=True)
    
    # If it's still too large, it might be the resolution limit or the image itself
    if buffer.tell() > (target_kb * 1024):
        print(f"Warning: Could not compress to {target_kb} KB. Final size: {buffer.tell() / 1024:.2f} KB")

    return buffer.getvalue()

# --- FastAPI Endpoint ---
@app.post("/compress/", tags=["Compression"])
async def compress_image_from_url(data: ImageURL):
    try:
        # 1. Download the image
        response = requests.get(data.url, stream=True, timeout=10)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)
        image_bytes = response.content
        
        # 2. Compress the image
        compressed_bytes = compress_image(image_bytes, data.target_kb, data.max_resolution)
        
        # 3. Return the compressed image
        return Response(
            content=compressed_bytes, 
            media_type="image/jpeg",
            headers={"Content-Disposition": "attachment; filename=compressed_image.jpg"}
        )
        
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Failed to download image from URL: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error during compression: {e}")
