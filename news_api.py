import uvicorn
from fastapi import FastAPI, Query, HTTPException
import feedparser
import httpx
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Optional
import hashlib
import uuid
import asyncio

import boto3

import os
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

from lite_worker import process_article

app = FastAPI(title="India News Aggregator")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# RSS list
RSS_SOURCES = {
    "timesofindiatop": "https://timesofindia.indiatimes.com/rssfeedstopstories.cms",
    "dainikjagranworld": "https://www.jagran.com/world-news-hindi.rss",
    "dainikjagranbusiness": "https://www.jagran.com/business-hindi.rss",
    "dainikbhaskarnational": "https://www.bhaskar.com/rss-feed/1061/",
    "dainikbhaskarentertainment": "https://www.bhaskar.com/rss-feed/entertainment/",
    "amarujalabreakingnews": "https://www.amarujala.com/rss/breaking-news.xml",
    "amarujalaUP": "https://www.amarujala.com/rss/uttar-pradesh.xml",
    "hindustantimessports": "https://www.hindustantimes.com/feeds/rss/photos/sports/rssfeed.xml"
}

jobs = {}

async def run_batch(job_id: str, news_items: list[dict]):
    for item in news_items:
        try:
            await process_article(item)   # liteworker
            jobs[job_id]["processed"] += 1
        except Exception as e:
            print("Error:", e)
            jobs[job_id]["status"] = "error"

        # WAIT 1 MINUTE AFTER EACH REEL
        await asyncio.sleep(60)

    jobs[job_id]["status"] = "completed"

def make_id(source_key: str, link: str):
    h = hashlib.sha1((source_key + link).encode()).hexdigest()
    return f"{source_key}-{h[:12]}"

async def extract_og_image(url: str) -> Optional[str]:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(url, headers={"User-Agent":"news-aggregator-bot/1.0"})
            if r.status_code != 200:
                return None
            soup = BeautifulSoup(r.text, "html.parser")
            og = soup.find("meta", property="og:image")
            if og and og.get("content"):
                return og["content"]
            # fallback: first image tag
            img = soup.find("img")
            if img and img.get("src"):
                return img["src"]
    except Exception:
        return None
    return None

async def fetch_feed_items(limit_per_feed=10):
    items = []
    async with httpx.AsyncClient(timeout=10) as client:
        for key, rss in RSS_SOURCES.items():
            try:
                # feedparser can accept bytes; fetch with httpx for consistency
                r = await client.get(rss, headers={"User-Agent":"news-aggregator-bot/1.0"})
                feed = feedparser.parse(r.content)
                for e in feed.entries[:limit_per_feed]:
                    link = e.get("link", "")
                    title = e.get("title", "")
                    summary = e.get("summary", "") or e.get("description","")
                    pub = None
                    if hasattr(e, 'published_parsed') and e.published_parsed:
                        pub = datetime(*e.published_parsed[:6]).isoformat() + "Z"
                    # try to get image from enclosure or media
                    image = None
                    if 'media_content' in e and len(e.media_content)>0:
                        image = e.media_content[0].get('url')
                    if not image and 'links' in e:
                        # check for enclosure
                        for l in e.links:
                            if l.get('rel') == 'enclosure' and l.get('type','').startswith('image'):
                                image = l.get('href'); break
                    # fallback: extract og:image from page
                    if not image and link:
                        image = await extract_og_image(link)
                    items.append({
                        "id": make_id(key, link),
                        "title": title,
                        "summary": summary,
                        "url": link,
                        "published_at": pub,
                        "image_url": image,
                        "source": key
                    })
            except Exception as ex:
                print("feed error", key, ex)
    return items

@app.get("/news")
async def get_news(count: int = Query(160, gt=80, le=200), sort: str = Query("latest", pattern="^(latest|popular)$")):
    items = await fetch_feed_items(limit_per_feed=20)
    # basic dedupe by url/id
    seen = {}
    dedup = []
    for it in items:
        if it['url'] not in seen:
            seen[it['url']] = True
            dedup.append(it)
    # sort
    if sort == "latest":
        dedup.sort(key=lambda x: x.get("published_at") or "", reverse=True)
    else:
        # Popular: items with images first
        dedup.sort(
            key=lambda x: bool(x.get("image_url")),
            reverse=True
        )
    return {"items": dedup[:count]}

@app.post("/reels/batch")
async def start_batch(news_items: list[dict]):
    job_id = str(uuid.uuid4())

    jobs[job_id] = {
        "total": len(news_items),
        "processed": 0,
        "status": "running"
    }

    asyncio.create_task(run_batch(job_id, news_items))

    return {"job_id": job_id}

@app.get("/reels/batch/{job_id}")
def get_job_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return {"error": "Job not found"}
    return job

@app.get("/reels/list")
def list_reels():
    response = s3.list_objects_v2(
        Bucket=S3_BUCKET,
        Prefix="reels/"
    )

    videos = []
    images = []

    for obj in response.get("Contents", []):
        key = obj["Key"]

        if key.endswith(".mp4"):
            videos.append({
                "key": key,
                "url": f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{key}"
            })

        elif key.endswith((".jpg", ".jpeg", ".png", ".gif")):
            images.append({
                "key": key,
                "url": f"https://{S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{key}"
            })

    return {
        "videos": videos,
        "images": images
    }

@app.delete("/reels/clear-bucket")
def clear_bucket():
    deleted_count = 0

    paginator = s3.get_paginator("list_objects_v2")

    try:
        for page in paginator.paginate(Bucket=S3_BUCKET):
            objects = page.get("Contents", [])

            if not objects:
                continue

            s3.delete_objects(
                Bucket=S3_BUCKET,
                Delete={
                    "Objects": [{"Key": obj["Key"]} for obj in objects]
                }
            )

            deleted_count += len(objects)

        return {
            "status": "success",
            "deleted_objects": deleted_count
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

if __name__ == "__main__":
    uvicorn.run("news_api:app", host="0.0.0.0", port=8000, reload=True)
