"""Renders still frames and tiles them into out/sheet.png for a visual check."""
import subprocess, sys

frames = [int(f) for f in sys.argv[1:]]
for f in frames:
    subprocess.run(["npx", "remotion", "still", "src/index.ts", "Demo", f"out/check_{f}.png", "--frame", str(f), "--overwrite"], check=True, capture_output=True)
cmd = ["ffmpeg", "-v", "error", "-y"]
for f in frames:
    cmd += ["-i", f"out/check_{f}.png"]
tiles = "".join(f"[{i}:v]scale=640:360[a{i}];" for i in range(len(frames)))
layout = "|".join(f"{(i % 2) * 640}_{(i // 2) * 360}" for i in range(len(frames)))
tiles += "".join(f"[a{i}]" for i in range(len(frames))) + f"xstack=inputs={len(frames)}:layout={layout}"
subprocess.run(cmd + ["-filter_complex", tiles, "out/sheet.png"], check=True)
