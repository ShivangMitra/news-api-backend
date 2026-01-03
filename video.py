from moviepy import *

VIDEO_W = 1080
VIDEO_H = 1920

def create_reel(image_path, audio_path, subtitles, output_path):
    audio = AudioFileClip(audio_path)
    duration = audio.duration

    # bg = (
    #     ImageClip(image_path)
    #     .resized(lambda t: 1 + 0.05 * (t / duration))
    #     .with_position("center")
    #     .with_duration(duration)
    # )

    # Load image first
    img = ImageClip(image_path)

    # Resize to fill height
    img = img.resized(height=VIDEO_H)

    # Calculate crop center ONCE (numbers, not lambdas)
    x_center = img.w / 2
    y_center = img.h / 2

    # Crop to 9:16
    bg = (
        img
        .cropped(
            x_center=x_center,
            y_center=y_center,
            width=VIDEO_W,
            height=VIDEO_H
        )
        .resized(lambda t: 1 + 0.05 * (t / duration))  # zoom CAN be lambda
        .with_position("center")
        .with_duration(duration)
    )

    subtitle_clips = []
    for sub in subtitles:
        txt = TextClip(
            text=sub["text"],
            font_size=60,
            color="yellow",
            method="caption",
            stroke_color="black",
            stroke_width=2,
            font="./assets/font/Hind-Bold.ttf",
            size=(900, None)
        ).with_position(lambda t: ("center", int(0.78 * VIDEO_H))).with_duration(sub["duration"]).with_start(sub["start"])

        subtitle_clips.append(txt)

    # video = CompositeVideoClip([bg] + subtitle_clips)
    video = CompositeVideoClip(
        [bg] + subtitle_clips,
        size=(VIDEO_W, VIDEO_H)  # FORCE portrait canvas
    )

    video = video.with_audio(audio)

    video.write_videofile(
        output_path,
        fps=30,
        codec="libx264",
        audio_codec="aac"
    )
