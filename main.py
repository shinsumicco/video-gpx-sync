#!/usr/bin/env python3
"""
Video-GPX Sync Tool - Main Script

Synchronizes video files with GPX files and generates images with GPS information.
"""

import argparse
import sys
from pathlib import Path

from src.core import VideoGPXSyncProcessor


def main():
    """Main function"""
    parser = argparse.ArgumentParser(
        description="Synchronize video and GPX log to generate images with GPS information.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Usage examples:
  python main.py video.mp4 track.gpx -o output -f 1.0
  python main.py video.mp4 track.gpx --output-dir ./results --fps 0.5
  python main.py video.mp4 track.gpx -o output -f 2.0 -q 95
  python main.py video.mp4 track.gpx --quality 85 --fps 1.0
        """,
    )

    parser.add_argument("video", type=str, help="Input video file (MP4)")

    parser.add_argument("gpx", type=str, help="Input GPX file")

    parser.add_argument("-o", "--output-dir", type=str, default="output", help="Output directory (default: output)")

    parser.add_argument("-f", "--fps", type=float, default=1.0, help="Frame extraction FPS (default: 1.0 = 1 frame per second)")

    parser.add_argument(
        "-q",
        "--quality",
        type=int,
        default=100,
        choices=range(1, 101),
        metavar="1-100",
        help="JPEG save quality (1-100, default: 100=highest quality)",
    )

    args = parser.parse_args()

    # Verify input files exist
    video_path = Path(args.video)
    gpx_path = Path(args.gpx)

    if not video_path.exists():
        print(f"Error: Video file not found: {video_path}", file=sys.stderr)
        sys.exit(1)

    if not gpx_path.exists():
        print(f"Error: GPX file not found: {gpx_path}", file=sys.stderr)
        sys.exit(1)

    try:
        # Initialize and run processor
        processor = VideoGPXSyncProcessor(
            video_path=str(video_path),
            gpx_path=str(gpx_path),
            output_dir=args.output_dir,
            target_fps=args.fps,
            jpeg_quality=args.quality,
        )

        processor.run()

    except KeyboardInterrupt:
        print("\n\nProcessing interrupted.", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"\nAn error occurred: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
