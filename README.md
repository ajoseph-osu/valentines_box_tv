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

- **Left Arrow**: channel up
- **Right Arrow**: channel down
- **S**: toggle “sticky static” (static stays until pressed again)
- **Q**: quit

## Notes

- Recommended format: H.264 MP4, 720p.
- If static clip is missing, the player will switch channels without the static transition.
