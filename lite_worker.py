from dwnImage import download_image
from script import generate_script
from voice import generate_voice
from video import create_reel
from subtitles import generate_subtitles

from moviepy import AudioFileClip

import shutil
import os
import gc
import time
import mimetypes
from pathlib import Path
from PIL import Image

import boto3

from dotenv import load_dotenv
load_dotenv()

AWS_REGION = os.getenv("AWS_REGION")
S3_BUCKET = os.getenv("S3_BUCKET")
AWS_ACCESS_KEY_ID_S3 = os.getenv("AWS_ACCESS_KEY_ID_S3")
AWS_SECRET_ACCESS_KEY_S3 = os.getenv("AWS_SECRET_ACCESS_KEY_S3")

s3 = boto3.client(
    "s3",
    region_name=AWS_REGION,
    aws_access_key_id=AWS_ACCESS_KEY_ID_S3,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY_S3
)

async def process_article(article):
    script = generate_script(article)
    voice_path = f"./tmp/{article['id']}.mp3"
    video_path = f"./tmp/{article['id']}.mp4"

    image_path = None

    try:

        generate_voice(script, voice_path)

        duration = get_audio_duration(voice_path)
        subtitles = generate_subtitles(script, duration)

        image_path = await download_image(article["image_url"])
        if image_path.endswith(".cms"):
            image_path = convert_cms_image(image_path)

        create_reel(
            image_path=image_path,
            audio_path=voice_path,
            subtitles=subtitles,
            output_path=video_path
        )

        image_s3_path = await upload_image_to_s3(image_path)
        video_url = await upload_to_storage(video_path)

    finally:
        # Cleanup audio file
        if voice_path:
            try:
                time.sleep(0.5)
                os.remove(voice_path)
            except Exception as e:
                print(f"Warning: failed to delete audio file {voice_path}: {e}")

def convert_cms_image(image_path: str) -> str:
    """
    Converts .cms image to jpg or png and returns new file path
    """
    img_path = Path(image_path)

    # Open image (Pillow auto-detects format)
    with Image.open(img_path) as img:
        # Convert to RGB if needed (JPEG requirement)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        new_path = img_path.with_suffix(".jpg")

        img.save(new_path, format="JPEG", quality=90)

    # Delete original .cms file
    img_path.unlink(missing_ok=True)

    return str(new_path)

def get_audio_duration(audio_path: str) -> float:
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    audio.close()
    del audio
    gc.collect()
    return duration

async def upload_image_to_s3(image_path: str) -> str:
    file_path = Path(image_path)
    file_name = file_path.name
    s3_key = f"reels/images/{file_name}"

    # Guess MIME type from file extension
    content_type, _ = mimetypes.guess_type(file_path)

    # Fallback if mimetypes fails
    if content_type is None:
        content_type = "application/octet-stream"

    try:
        s3.upload_file(
            Filename=str(file_path),
            Bucket=S3_BUCKET,
            Key=s3_key,
            ExtraArgs={
                "ContentType": content_type
            }
        )

        return f"s3://{S3_BUCKET}/{s3_key}"

    finally:
        if file_path.exists():
            os.remove(file_path)

async def upload_to_storage(video_path: str) -> str:
    file_path = Path(video_path)
    file_name = file_path.name
    s3_key = f"reels/lite/{file_name}"

    try:
        # Upload to S3
        s3.upload_file(
            Filename=str(file_path),
            Bucket=S3_BUCKET,
            Key=s3_key,
            ExtraArgs={
                "ContentType": "video/mp4"
            }
        )

        s3_url = f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{s3_key}"
        return s3_url

    finally:
        # Cleanup local file (always runs)
        if file_path.exists():
            try:
                os.remove(file_path)
            except Exception as e:
                print(f"Warning: failed to delete local file {file_path}: {e}")