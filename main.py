"""Preview or export a personalized Christmas animation."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from time import perf_counter
import uuid

from greeting import load_config
from scene import ChristmasScene, END_TIME

DEFAULT_CONFIG = Path(__file__).with_name("greeting.json")


def stage_width(text):
    width = int(text)
    if not 480 <= width <= 3840 or width % 16:
        raise argparse.ArgumentTypeError("width must be a multiple of 16 between 480 and 3840")
    return width


def positive_fps(text):
    fps = int(text)
    if not 1 <= fps <= 60:
        raise argparse.ArgumentTypeError("fps must be between 1 and 60")
    return fps


def finite_seconds(text):
    from math import isfinite
    at = float(text)
    if not isfinite(at) or at < 0:
        raise argparse.ArgumentTypeError("time must be a finite number at or after 0 seconds")
    return at


def parse_args(argv=None):
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--config", type=Path, default=argparse.SUPPRESS, help="path to a greeting JSON file")
    shared.add_argument("--width", type=stage_width, default=argparse.SUPPRESS,
                        help="stage width (default: 1024)")
    shared.add_argument("--seed", type=int, default=argparse.SUPPRESS, help="particle seed (default: 1225)")
    shared.add_argument("--hide-code", action="store_true", default=argparse.SUPPRESS,
                        help="hide the decorative code in the upper left")
    parser = argparse.ArgumentParser(description=__doc__, parents=[shared])
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("play", parents=[shared], help="open the animation window (default)")
    snapshot = commands.add_parser("snapshot", parents=[shared], help="save a frame")
    snapshot.add_argument("--at", type=finite_seconds, default=15., help="timestamp in seconds")
    snapshot.add_argument("--output", type=Path, default=Path("preview.png"), help="PNG or JPEG destination")
    export = commands.add_parser("export", parents=[shared], help="render a 20-second MP4")
    export.add_argument("--output", type=Path, default=Path("christmas.mp4"), help="MP4 destination")
    export.add_argument("--fps", type=positive_fps, default=30, help="frames per second (default: 30)")
    export.add_argument("--ffmpeg", help="path to an FFmpeg executable")
    args = parser.parse_args(argv)
    for name, value in {"config": DEFAULT_CONFIG, "width": 1024, "seed": 1225, "hide_code": False}.items():
        if not hasattr(args, name):
            setattr(args, name, value)
    return args


def play(scene):
    try:
        import tkinter as tk
    except ImportError as error:
        raise RuntimeError("Live playback needs Tk. Install tkinter for your Python or use snapshot/export.") from error
    from PIL import Image, ImageTk

    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise RuntimeError(f"Could not open a Tk window. Use snapshot/export on a headless system. ({error})") from error
    root.title("Christmas Tree")
    width = min(scene.width, root.winfo_screenwidth() - 70,
                round((root.winfo_screenheight() - 105) * 16 / 9))
    root.geometry(f"{width}x{round(width * 9 / 16)}")
    root.minsize(480, 270)
    canvas = tk.Canvas(root, background="black", highlightthickness=0)
    canvas.pack(expand=True, fill="both")
    image_item = canvas.create_image(0, 0)
    photo = None
    start = perf_counter()
    pause = None
    fullscreen = False

    def toggle_pause(_event):
        nonlocal start, pause
        now = perf_counter()
        if pause is None:
            pause = now
        else:
            start += now - pause
            pause = None

    def restart(_event):
        nonlocal start, pause
        start = perf_counter()
        pause = None

    def toggle_fullscreen(_event):
        nonlocal fullscreen
        fullscreen = not fullscreen
        root.attributes("-fullscreen", fullscreen)

    cached_frame = None
    cached_time = None

    def tick():
        nonlocal photo, cached_frame, cached_time
        before = perf_counter()
        t = (before if pause is None else pause) - start
        if cached_time != t:
            cached_frame = scene.render(t)
            cached_time = t
        view_width, view_height = canvas.winfo_width(), canvas.winfo_height()
        scale = min(view_width / scene.width, view_height / scene.height)
        target = (max(1, round(scene.width * scale)), max(1, round(scene.height * scale)))
        image = cached_frame
        if target != image.size:
            image = image.resize(target, Image.Resampling.BILINEAR)
        photo = ImageTk.PhotoImage(image, master=root)
        canvas.coords(image_item, view_width // 2, view_height // 2)
        canvas.itemconfigure(image_item, image=photo)
        root.after(max(1, 33 - round((perf_counter() - before) * 1000)), tick)

    root.bind("<space>", toggle_pause)
    root.bind("<KeyPress-r>", restart)
    root.bind("<KeyPress-R>", restart)
    root.bind("<F11>", toggle_fullscreen)
    root.bind("<Escape>", lambda _event: root.destroy())
    root.after(1, tick)
    root.mainloop()


def snapshot(scene, at, output):
    if output.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("Use a .png, .jpg or .jpeg filename for a snapshot.")
    output.parent.mkdir(parents=True, exist_ok=True)
    options = {"quality": 95, "subsampling": 0} if output.suffix.lower() != ".png" else {}
    scene.render(at).save(output, **options)


def find_ffmpeg(explicit):
    if explicit:
        return explicit
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    try:
        import imageio_ffmpeg
    except ImportError as error:
        raise RuntimeError("Install FFmpeg, pass --ffmpeg PATH, or run python -m pip install imageio-ffmpeg.") from error
    return imageio_ffmpeg.get_ffmpeg_exe()


def export(scene, output, fps, explicit_ffmpeg):
    if output.suffix.lower() != ".mp4":
        raise ValueError("Use an .mp4 filename for a video export.")
    executable = find_ffmpeg(explicit_ffmpeg)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.stem}-{uuid.uuid4().hex}.mp4")
    command = [
        executable, "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{scene.width}x{scene.height}", "-r", str(fps), "-i", "pipe:0", "-an",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(temporary),
    ]
    try:
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                for index in range(round(END_TIME * fps)):
                    if index % (fps * 4) == 0:
                        print(f"Rendering {index // fps}/{END_TIME:g} s", file=sys.stderr, flush=True)
                    encoder.stdin.write(scene.render(index / fps).tobytes())
                encoder.stdin.close()
            except (BrokenPipeError, OSError) as error:
                encoder.kill()
                raise RuntimeError("FFmpeg stopped while encoding the video. See its error above.") from error
            except BaseException:
                encoder.kill()
                raise
            if encoder.wait():
                raise RuntimeError("FFmpeg could not encode the video. See its error above.")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    args = parse_args(argv)
    try:
        config = load_config(args.config)
        scene = ChristmasScene(config, args.width, args.width * 9 // 16, args.seed, not args.hide_code)
        if args.command == "snapshot":
            snapshot(scene, args.at, args.output)
        elif args.command == "export":
            export(scene, args.output, args.fps, args.ffmpeg)
        else:
            play(scene)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Christmas Tree: {error}", file=sys.stderr)
        return 1
    if args.command in ("snapshot", "export"):
        print(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
