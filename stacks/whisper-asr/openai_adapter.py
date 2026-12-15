"""Translate OpenAI-style multipart requests for Whisper ASR's native API."""

from pathlib import PurePath

import requests
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

app = FastAPI()
ASR_URL = "http://whisper-asr:9000/asr"
MAX_AUDIO_BYTES = 25 * 1024 * 1024
OUTPUT_FORMATS = {
    "json": ("json", "application/json"),
    "verbose_json": ("json", "application/json"),
    "text": ("txt", "text/plain"),
    "srt": ("srt", "application/x-subrip"),
    "vtt": ("vtt", "text/vtt"),
}


@app.post("/v1/audio/transcriptions")
def transcribe(
    file: UploadFile = File(...),
    model: str = Form(...),
    language: str | None = Form(None),
    prompt: str | None = Form(None),
    response_format: str = Form("json"),
    temperature: float = Form(0),
):
    if not model.strip():
        raise HTTPException(400, "A model is required")
    if response_format not in OUTPUT_FORMATS:
        raise HTTPException(400, "Supported response formats are json, verbose_json, text, srt and vtt")
    if temperature != 0:
        raise HTTPException(400, "The Whisper ASR service controls sampling")
    if not file.size or file.size > MAX_AUDIO_BYTES:
        raise HTTPException(400, "Provide an audio file between 1 byte and 25 MiB")

    output, media_type = OUTPUT_FORMATS[response_format]
    params = {"output": output}
    if language:
        params["language"] = language
    if prompt:
        params["initial_prompt"] = prompt
    filename = PurePath(file.filename or "audio").name
    try:
        result = requests.post(
            ASR_URL,
            params=params,
            files={"audio_file": (filename, file.file, file.content_type)},
            timeout=(5, 110),
        )
    except requests.Timeout:
        raise HTTPException(504, "Whisper ASR timed out") from None
    except requests.RequestException:
        raise HTTPException(502, "Whisper ASR is unavailable") from None

    if result.status_code in (400, 422):
        raise HTTPException(422, "Whisper ASR could not process the upload")
    if not result.ok:
        raise HTTPException(502, "Whisper ASR returned an error")
    if output == "json":
        try:
            transcript = result.json()
            text = transcript["text"]
        except (ValueError, TypeError, KeyError):
            raise HTTPException(502, "Whisper ASR returned an invalid transcript") from None
        if not isinstance(text, str):
            raise HTTPException(502, "Whisper ASR returned an invalid transcript")
        if response_format == "verbose_json":
            segments = transcript.get("segments") or []
            return {
                "task": "transcribe",
                "language": transcript.get("language") or language or "und",
                "duration": transcript.get("duration") or max((segment["end"] for segment in segments), default=0),
                "segments": segments,
                "text": text,
            }
        return {"text": text}
    return Response(result.content, media_type=media_type)
