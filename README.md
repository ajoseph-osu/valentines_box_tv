# Valentine's TV Channel Player

This project plays looping "channels" on a Raspberry Pi and lets you switch channels with the arrow keys. A short static/noise clip can play on channel changes and occasionally at random to mimic a CRT.

## Folder layout

```
valentines_tv/
  media/
    channels/
      014/
        video.mp4
      015/
        video.mp4
      ...
    transitions/
      static.mp4
  scripts/
    channel_player.py
```

- **Channels**: one subfolder per channel number (zero‑padded recommended). Put exactly one video file in each folder.
- **Static transition**: add a short static/noise clip at `media/transitions/static.mp4`.

## Quick start (Pi)

1. Copy your channel videos into `media/channels/###/video.mp4`.
2. Add a static clip to `media/transitions/static.mp4` (optional but recommended).
3. Install mpv on the Pi.
4. Run the player:

```
python3 scripts/channel_player.py
```

## Key controls

- **Z**: previous clip / channel up
- **X**: next clip / channel down
- **Left Arrow**: channel up (channels mode only)
- **Right Arrow**: channel down (channels mode only)
- **S**: toggle “sticky static” (channels mode only)
- **Q**: quit

## Notes

- Recommended format: H.264 MP4, 720p.
- If static clip is missing, the player will switch channels without the static transition.
- Default playback mode is playlist (plays all clips in order and loops the collection).

## Convert iPhone videos on the Pi

Hardware-accelerated (preferred if available):

```
ffmpeg -i input.mov -vf "scale=-2:720,fps=30" -c:v h264_v4l2m2m -b:v 2M -maxrate 2M -bufsize 4M -c:a aac -b:a 128k -movflags +faststart output.mp4
```

CPU fallback (works everywhere, slower):

```
ffmpeg -i input.mov -vf "scale=-2:720,fps=30" -c:v libx264 -preset veryfast -profile:v high -level 4.0 -crf 23 -maxrate 2M -bufsize 4M -c:a aac -b:a 128k -movflags +faststart output.mp4
```

## Choppy playback fixes

1. Convert to H.264 MP4 at 720p, 30fps (HEVC often stutters).
2. Keep bitrate around 2 Mbps for smooth looping.
3. Use shorter clips (30–60 seconds) to reduce IO overhead.
4. Store files locally on the SD card (avoid network drives).
5. If still choppy, consider adding mpv hardware decode ("--hwdec=auto") in the script.
