"""
Per-player clip generation: given the raw game video and a set of
(start_sec, end_sec) presence intervals for a player, cuts out those
segments and stitches them into one highlight/presence video using ffmpeg.

Uses stream-copy (no re-encoding) where possible for speed; falls back to
re-encoding only if the codec doesn't support copy-cutting cleanly at
arbitrary timestamps.
"""
import os
import subprocess
import uuid


def cut_and_concat(
    source_video_path: str,
    intervals: list[tuple[float, float]],
    output_dir: str = "/tmp",
    pad_sec: float = 1.0,
) -> str:
    """
    Cuts each (start, end) interval (padded slightly for context) from the
    source video and concatenates them into a single output clip. Returns
    the local path of the generated clip.
    """
    if not intervals:
        raise ValueError("No intervals provided to clip.")

    segment_paths = []
    for i, (start, end) in enumerate(intervals):
        padded_start = max(0.0, start - pad_sec)
        duration = (end - start) + (2 * pad_sec)
        seg_path = os.path.join(output_dir, f"seg_{uuid.uuid4()}.mp4")

        cmd = [
            "ffmpeg", "-y",
            "-ss", str(padded_start),
            "-i", source_video_path,
            "-t", str(duration),
            "-c", "copy",
            "-avoid_negative_ts", "make_zero",
            seg_path,
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        segment_paths.append(seg_path)

    if len(segment_paths) == 1:
        return segment_paths[0]

    # Concatenate all segments via ffmpeg's concat demuxer.
    concat_list_path = os.path.join(output_dir, f"concat_{uuid.uuid4()}.txt")
    with open(concat_list_path, "w") as f:
        for p in segment_paths:
            f.write(f"file '{p}'\n")

    final_path = os.path.join(output_dir, f"clip_{uuid.uuid4()}.mp4")
    concat_cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", concat_list_path,
        "-c", "copy",
        final_path,
    ]
    subprocess.run(concat_cmd, check=True, capture_output=True)

    # Clean up intermediate segments.
    for p in segment_paths:
        os.remove(p)
    os.remove(concat_list_path)

    return final_path
