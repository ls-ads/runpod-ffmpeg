# RunPod FFmpeg Serverless Endpoint

This repository provides a RunPod serverless worker for FFmpeg, leveraging [ffmpeg-serve](https://github.com/ls-ads/ffmpeg-serve) as a background processing engine.

## Usage

The endpoint accepts JSON input with the following fields:

- `input_url`: (Optional) URL to the input media file.
- `input_base64`: (Optional) Base64 encoded input media.
- `ffmpeg_args`: (Optional) Comma-separated FFmpeg arguments (default: `-c:v,libx264,-preset,fast`).
- `output_ext`: (Optional) The desired output extension (default: `mp4`).

### Example Input

```json
{
  "input": {
    "input_url": "https://example.com/video.mp4",
    "ffmpeg_args": "-c:v,libx264,-preset,ultrafast",
    "output_ext": "mp4"
  }
}
```

### Example Response

```json
{
  "output_base64": "...",
  "output_ext": "mp4",
  "ffmpeg_args": "-c:v,libx264,-preset,ultrafast"
}
```

## Development

### Building the Image

```bash
docker build -t runpod-ffmpeg:latest .
```

### Local Testing

You can use the [RunPod Python SDK](https://github.com/runpod/runpod-python) to test the worker locally if you have the environment set up.

## License

MIT
