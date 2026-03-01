import runpod
from runpod import RunPodLogger
from pydantic import BaseModel, ValidationError, model_validator
from typing import Optional, List
import os
import subprocess
import requests
import time
import base64
import sys
import uuid
from io import BytesIO

log = RunPodLogger()

class InputPayload(BaseModel):
    input_url: Optional[str] = None
    input_base64: Optional[str] = None
    input_path: Optional[str] = None
    output_path: Optional[str] = None
    ffmpeg_args: str = "-c:v,libx264,-preset,fast"
    output_ext: str = "mp4"

    @model_validator(mode='after')
    def check_input_provided(self):
        if not self.input_url and not self.input_base64 and not self.input_path:
            raise ValueError("No input media provided. Please provide input_url, input_base64, or input_path.")
        return self

def wait_for_server(port=8080):
    url = f"http://localhost:{port}/health"
    for _ in range(30):
        try:
            r = requests.get(url, timeout=2)
            if r.status_code == 200:
                return True
        except:
            pass
        time.sleep(1)
    return False

def initialize_worker():
    """Start the ffmpeg-serve HTTP server."""
    log.info("Initializing RunPod FFmpeg Worker...")

    # GPU discovery (optional, ffmpeg-serve handles -1 for CPU)
    gpu_id = os.environ.get("GPU_ID", "-1")
    
    log.info(f"Starting ffmpeg-serve HTTP server on port 8080 (GPU: {gpu_id})...")
    # Note: ffmpeg-serve binary will be at /app/ffmpeg-serve in the container
    serve_cmd = ["/app/ffmpeg-serve", "server", "start", "-p", "8080", "-g", gpu_id]
    serve_proc = subprocess.Popen(serve_cmd, stdout=sys.stdout, stderr=sys.stderr)

    if not wait_for_server(8080):
        log.error("Failed to wait for ffmpeg-serve to become healthy.")
        sys.exit(1)

    log.info("ffmpeg-serve is warmed up and ready!")
    return serve_proc

def fetch_media(input_url, input_base64, job_id=None):
    """Fetch media from URL or decode from base64."""
    log.debug("Fetching and decoding media...", request_id=job_id)
    if input_base64:
        if ";base64," in input_base64:
            input_base64 = input_base64.split(";base64,")[1]
        media_bytes = base64.b64decode(input_base64)
        filename = f"input_{uuid.uuid4().hex}"
    else:
        r = requests.get(input_url)
        r.raise_for_status()
        media_bytes = r.content
        filename = os.path.basename(input_url) or f"input_{uuid.uuid4().hex}"
    return media_bytes, filename

def process_media(media_bytes, filename, ffmpeg_args, output_ext, job_id=None):
    """Proxy media to ffmpeg-serve for processing."""
    log.debug(f"Processing media via ffmpeg-serve with args: {ffmpeg_args}", request_id=job_id)
    
    files = {'file': (filename, media_bytes, 'application/octet-stream')}
    # ffmpeg-serve expects args as a comma-separated query parameter
    url = f"http://localhost:8080/process?args={ffmpeg_args}"
    
    r = requests.post(url, files=files)
    r.raise_for_status()
    out_bytes = r.content
    
    b64_out = base64.b64encode(out_bytes).decode("utf-8")
    return b64_out

# Load server globally
initialize_worker()

def handler(job):
    job_id = job.get('id')
    try:
        # Input validation
        try:
            payload = InputPayload.model_validate(job.get('input', {}))
        except ValidationError as e:
            log.error(f"Validation error: {e}", request_id=job_id)
            return {"error": str(e)}
        
        # Fetch/decode media or use local path
        if payload.input_path:
            abs_input = payload.input_path
            if not abs_input.startswith("/"):
                abs_input = os.path.join("/workspace", abs_input)

            if not os.path.exists(abs_input):
                return {"error": f"Input path not found: {abs_input}"}
            
            out_file = payload.output_path or f"out_{uuid.uuid4().hex}.{payload.output_ext}"
            abs_output = out_file
            if not abs_output.startswith("/"):
                abs_output = os.path.join("/workspace", abs_output)

            os.makedirs(os.path.dirname(abs_output), exist_ok=True)

            log.info(f"Processing local file: {abs_input} -> {abs_output}")
            
            # For local files, we use the HTTP API but with a special trick or just use ffmpeg?
            # ffmpeg-serve might not support 'local' files via HTTP easily if it's strict on uploads.
            # But we can just use the ffmpeg binary directly since it's in the path.
            # ffmpeg-serve is mostly for the HTTP-to-FFmpeg bridge.
            cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", abs_input] 
            cmd += [arg for arg in payload.ffmpeg_args.split(",") if arg] 
            cmd += ["-y", abs_output]
            
            try:
                subprocess.run(cmd, check=True)
                return {
                    "output_path": out_file,
                    "ffmpeg_args": payload.ffmpeg_args
                }
            except subprocess.CalledProcessError as e:
                return {"error": f"FFmpeg failed: {str(e)}"}

        input_url = payload.input_url
        input_base64 = payload.input_base64
        ffmpeg_args = payload.ffmpeg_args
        output_ext = payload.output_ext

        # Fetch/decode media
        media_bytes, filename = fetch_media(input_url, input_base64, job_id=job_id)

        # Process media
        b64_out = process_media(media_bytes, filename, ffmpeg_args, output_ext, job_id=job_id)

        log.info("Processing completed successfully", request_id=job_id)

        return {
            "output_base64": b64_out,
            "output_ext": output_ext,
            "ffmpeg_args": ffmpeg_args
        }

    except Exception as e:
        log.error(f"An error occurred: {str(e)}", request_id=job_id)
        return {"error": str(e)}

if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
