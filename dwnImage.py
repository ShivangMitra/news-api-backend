import httpx
import os
import tempfile
from pathlib import Path

async def download_image(image_url: str) -> str:
    temp_dir = f"./tmp_image/"
    filename = Path(image_url).name.split("?")[0] or "news.jpg"
    local_path = os.path.join(temp_dir, filename)

    headers = {
        "User-Agent": "Mozilla/5.0 (NewsReelBot/1.0)",
        "Referer": image_url
    }

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(image_url, headers=headers)
        r.raise_for_status()

        with open(local_path, "wb") as f:
            f.write(r.content)

    return local_path
