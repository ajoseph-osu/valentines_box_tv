#!/usr/bin/env python3
import argparse
import curses
import json
import os
import random
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}


@dataclass
class Channel:
    number: int
    path: Path


@dataclass
class PlayerState:
    current_index: int = 0
    switch_in_progress: bool = False
    sticky_static: bool = False


def find_channels(channels_dir: Path) -> List[Channel]:
    channels: List[Channel] = []
    if not channels_dir.exists():
        return channels

    for child in channels_dir.iterdir():
        if not child.is_dir():
            continue
        try:
            number = int(child.name)
        except ValueError:
            continue

        video_path = None
        for file in child.iterdir():
            if file.is_file() and file.suffix.lower() in VIDEO_EXTS:
                video_path = file
                break
        if video_path:
            channels.append(Channel(number=number, path=video_path))

    channels.sort(key=lambda c: c.number)
    return channels


def wait_for_socket(path: Path, timeout: float = 5.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        if path.exists():
            return True
        time.sleep(0.05)
    return False


def send_mpv_command(sock_path: Path, command: List) -> None:
    payload = json.dumps({"command": command}).encode("utf-8") + b"\n"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.connect(str(sock_path))
        client.sendall(payload)


def launch_mpv(sock_path: Path, loop_playlist: bool) -> subprocess.Popen:
    cmd = [
        "mpv",
        "--idle=yes",
        "--force-window=yes",
        "--fullscreen",
        "--no-terminal",
        "--really-quiet",
        "--input-terminal=no",
        "--input-default-bindings=no",
        "--input-vo-keyboard=no",
        "--loop-file=inf",
        "--loop-playlist=inf" if loop_playlist else "--loop-playlist=no",
        "--input-ipc-server=" + str(sock_path),
    ]
    return subprocess.Popen(cmd)


def play_file(sock_path: Path, file_path: Path) -> None:
    send_mpv_command(sock_path, ["loadfile", str(file_path), "replace"])


def play_static_then_channel(
    sock_path: Path,
    static_path: Optional[Path],
    channel_path: Path,
    duration: float,
    state: PlayerState,
    lock: threading.Lock,
) -> None:
    with lock:
        if state.switch_in_progress:
            return
        state.switch_in_progress = True

    try:
        if static_path and static_path.exists():
            play_file(sock_path, static_path)
            time.sleep(duration)
        play_file(sock_path, channel_path)
    finally:
        with lock:
            state.switch_in_progress = False


def random_static_worker(
    sock_path: Path,
    static_path: Optional[Path],
    get_current_channel: callable,
    state: PlayerState,
    lock: threading.Lock,
    stop_event: threading.Event,
    min_interval: float,
    max_interval: float,
    duration: float,
) -> None:
    while not stop_event.is_set():
        delay = random.uniform(min_interval, max_interval)
        stop_event.wait(delay)
        if stop_event.is_set():
            break
        with lock:
            if state.sticky_static or state.switch_in_progress:
                continue
        channel_path = get_current_channel()
        if channel_path:
            play_static_then_channel(
                sock_path,
                static_path,
                channel_path,
                duration,
                state,
                lock,
            )


def run(stdscr, args) -> int:
    channels_dir = Path(args.channels_dir).resolve()
    static_path = Path(args.static_path).resolve() if args.static_path else None
    sock_path = Path(args.ipc_socket)

    channels = find_channels(channels_dir)
    if not channels:
        print("No channels found. Add videos under media/channels/###/video.mp4")
        return 1

    if sock_path.exists():
        sock_path.unlink()

    playlist_mode = args.mode == "playlist"
    mpv_proc = launch_mpv(sock_path, loop_playlist=playlist_mode)
    try:
        if not wait_for_socket(sock_path):
            print("mpv IPC socket did not appear. Is mpv installed?")
            return 1

        state = PlayerState(current_index=0)
        lock = threading.Lock()
        stop_event = threading.Event()

        def current_channel_path() -> Optional[Path]:
            if not channels:
                return None
            return channels[state.current_index].path

        if playlist_mode:
            play_file(sock_path, channels[0].path)
            for channel in channels[1:]:
                send_mpv_command(sock_path, ["loadfile", str(channel.path), "append"])
        else:
            play_file(sock_path, channels[state.current_index].path)

        if not playlist_mode:
            static_thread = threading.Thread(
                target=random_static_worker,
                args=(
                    sock_path,
                    static_path,
                    current_channel_path,
                    state,
                    lock,
                    stop_event,
                    args.random_min,
                    args.random_max,
                    args.static_duration,
                ),
                daemon=True,
            )
            static_thread.start()

        curses.curs_set(0)
        stdscr.nodelay(True)
        stdscr.keypad(True)

        while True:
            key = stdscr.getch()
            if key == -1:
                time.sleep(0.02)
                continue

            if key in (ord("q"), ord("Q")):
                break
            if key in (ord("s"), ord("S")):
                if playlist_mode:
                    continue
                with lock:
                    state.sticky_static = not state.sticky_static
                if state.sticky_static and static_path and static_path.exists():
                    play_file(sock_path, static_path)
                elif not state.sticky_static:
                    play_file(sock_path, channels[state.current_index].path)
                continue

            if playlist_mode:
                if key in (ord("z"), ord("Z")):
                    send_mpv_command(sock_path, ["playlist-prev", "weak"])
                elif key in (ord("x"), ord("X")):
                    send_mpv_command(sock_path, ["playlist-next", "weak"])
                else:
                    continue
                continue

            if key in (ord("z"), ord("Z"), curses.KEY_LEFT):
                # Channel up
                state.current_index = (state.current_index + 1) % len(channels)
            elif key in (ord("x"), ord("X"), curses.KEY_RIGHT):
                # Channel down
                state.current_index = (state.current_index - 1) % len(channels)
            else:
                continue

            if state.sticky_static:
                continue

            thread = threading.Thread(
                target=play_static_then_channel,
                args=(
                    sock_path,
                    static_path,
                    channels[state.current_index].path,
                    args.static_duration,
                    state,
                    lock,
                ),
                daemon=True,
            )
            thread.start()

    finally:
        stop_event.set()
        try:
            if sock_path.exists():
                try:
                    send_mpv_command(sock_path, ["quit"])
                except Exception:
                    pass
            mpv_proc.terminate()
        except Exception:
            pass

    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Valentine TV channel player")
    parser.add_argument(
        "--channels-dir",
        default="media/channels",
        help="Folder containing channel subfolders",
    )
    parser.add_argument(
        "--static-path",
        default="media/transitions/static.mp4",
        help="Static/noise clip path",
    )
    parser.add_argument(
        "--static-duration",
        type=float,
        default=0.6,
        help="Seconds to show static on channel change",
    )
    parser.add_argument(
        "--random-min",
        type=float,
        default=18.0,
        help="Minimum seconds between random static",
    )
    parser.add_argument(
        "--random-max",
        type=float,
        default=45.0,
        help="Maximum seconds between random static",
    )
    parser.add_argument(
        "--ipc-socket",
        default="/tmp/valentines_tv_mpv.sock",
        help="mpv IPC socket path",
    )
    parser.add_argument(
        "--mode",
        choices=["channels", "playlist"],
        default="playlist",
        help="Playback mode: channels (static + random noise) or playlist",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    try:
        sys.exit(curses.wrapper(run, args))
    except KeyboardInterrupt:
        sys.exit(0)
