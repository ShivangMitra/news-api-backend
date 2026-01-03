import os

import boto3

from dotenv import load_dotenv
load_dotenv()

AWS_ACCESS_KEY_ID_POLLY = os.getenv("AWS_ACCESS_KEY_ID_POLLY")
AWS_SECRET_ACCESS_KEY_POLLY = os.getenv("AWS_SECRET_ACCESS_KEY_POLLY")

polly = boto3.client("polly", region_name="ap-south-1", aws_access_key_id=AWS_ACCESS_KEY_ID_POLLY, aws_secret_access_key=AWS_SECRET_ACCESS_KEY_POLLY)

def generate_voice(lines, output_path):
    text = lines

    response = polly.synthesize_speech(
        Text=text,
        TextType="text",
        OutputFormat="mp3",
        VoiceId="Aditi"
    )

    with open(output_path, "wb") as f:
        f.write(response["AudioStream"].read())
