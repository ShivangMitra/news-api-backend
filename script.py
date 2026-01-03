import os
import json
import re
import google.generativeai as genai
from deep_translator import GoogleTranslator

from dotenv import load_dotenv
load_dotenv()

GOOGLE_AI_API_KEY = os.getenv("GOOGLE_AI_API_KEY")

genai.configure(api_key=GOOGLE_AI_API_KEY)

model = genai.GenerativeModel("models/gemini-2.5-flash-lite")
# model = genai.GenerativeModel("models/gemini-2.5-pro")

def hinglish_to_hindi(text: str) -> str:
    return GoogleTranslator(source="auto", target="hi").translate(text)

def generate_script(article):
    prompt = f"""
You are writing a short spoken news script for a vertical video.

Rules:
- Output MUST be one continuous paragraph
- 40 to 60 words total (NOT LESS)
- Simple English
- Neutral news reporting tone
- No emojis, hashtags, or clickbait
- Complete sentences only
- Do NOT stop mid sentence

News:
Title: {article['title']}
Summary: {article['summary']}
"""

    response = model.generate_content(
        prompt, generation_config={"temperature": 0.4,"max_output_tokens": 150}
    )

    raw_text = response.text.strip()

    # remove line breaks
    raw_text = raw_text.replace("\n", " ").replace("\r", " ")

    # collapse multiple spaces
    raw_text = re.sub(r"\s+", " ", raw_text)

    hindi_text = hinglish_to_hindi(raw_text)

    return str(hindi_text)

