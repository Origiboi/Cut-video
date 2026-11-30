"""Cut and join videos listed in cuts.csv. Usage: python3 cut.py VIDEO_DIR CUTS_CSV OUTPUT"""
import csv, subprocess, sys, tempfile
from pathlib import Path

src, cuts, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
with open(cuts, newline="") as f:
    rows = list(csv.DictReader(f))

def run(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)

with tempfile.TemporaryDirectory() as tmp:
    parts = []
    for i, row in enumerate(rows):
        start, length = float(row["start"]), float(row["end"]) - float(row["start"])
        clip = src / row["file"]
        info = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=color_space", "-of", "csv=p=0", str(clip)], text=True)
        # iPhone HDR footage is BT.2020; convert it to normal BT.709 colour
        colour = ("scale=in_color_matrix=bt2020:out_color_matrix=bt709,format=yuv420p,"
                  "eq=contrast=1.12:gamma=0.90:saturation=1.07," if "bt2020" in info else "")
        video = (colour + "scale=720:1280:force_original_aspect_ratio=decrease,"
                 "pad=720:1280:(ow-iw)/2:(oh-ih)/2,fps=30000/1001,setsar=1,format=yuv420p")
        audio = ("highpass=f=100,afftdn=nr=10:nf=-45,alimiter=limit=0.25:level=false,"
                 f"afade=t=in:d=0.08,afade=t=out:st={length - 0.08}:d=0.08,aresample=48000,apad=whole_dur={length}")
        part = Path(tmp) / f"{i:03}.mov"
        run("-ss", start, "-t", length, "-i", clip, "-map", "0:v:0", "-map", "0:a:0",
            "-vf", video, "-af", audio, "-c:v", "libx264", "-crf", "20",
            "-c:a", "pcm_s16le", "-ac", "2", "-t", length, part)
        parts.append(part)
    listing = Path(tmp) / "list.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in parts))
    run("-f", "concat", "-safe", "0", "-i", listing, "-c:v", "copy",
        "-af", "loudnorm=I=-18:TP=-1.5:LRA=11,aresample=48000",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out)
print("Created", out)
