def generate_subtitles(lines, audio_duration, max_words=7):

    words = lines.split()
    chunks = []
    current_chunk = []

    for word in words:
        current_chunk.append(word)
        if len(current_chunk) >= max_words:
            chunks.append(" ".join(current_chunk))
            current_chunk = []

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    per_chunk_duration = audio_duration / len(chunks)

    subs = []
    current_time = 0.0

    for chunk in chunks:
        subs.append({
            "text": chunk,
            "start": current_time,
            "duration": per_chunk_duration
        })
        current_time += per_chunk_duration

    return subs
