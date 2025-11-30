"""Main processing class"""

import csv
from pathlib import Path
from typing import List

from tqdm import tqdm

from ..processors import ExifWriter, GPXParser, TimeSynchronizer, VideoProcessor


class VideoGPXSyncProcessor:
    """Main class that orchestrates video and GPX log synchronization processing"""

    def __init__(self, video_path: str, gpx_path: str, output_dir: str, target_fps: float = 1.0, jpeg_quality: int = 100):
        """
        Initialize

        Args:
            video_path: Path to video file
            gpx_path: Path to GPX file
            output_dir: Output directory
            target_fps: FPS to extract (default: 1.0 = 1 frame per second)
            jpeg_quality: JPEG save quality (1-100, default: 100=highest quality)
        """
        self.video_path = Path(video_path)
        self.gpx_path = Path(gpx_path)
        self.output_dir = Path(output_dir)
        self.target_fps = target_fps
        self.jpeg_quality = jpeg_quality

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Create image output directory
        self.images_dir = self.output_dir / "images"
        self.images_dir.mkdir(exist_ok=True)

        # Initialize processors
        print("=" * 60)
        print("Video-GPX Sync Tool")
        print("=" * 60)

        self.gpx_parser = GPXParser(str(self.gpx_path))
        self.video_processor = VideoProcessor(str(self.video_path))
        self.time_synchronizer = TimeSynchronizer(self.video_processor, self.gpx_parser)

    def run(self) -> None:
        """Execute main processing"""
        try:
            # 1. Time synchronization
            self.time_synchronizer.interactive_sync()

            # 2. Batch processing of frame extraction, GPS data association, and image saving
            print("\n" + "=" * 60)
            print("Frame Extraction and GPS Data Association")
            print("=" * 60)

            # List to hold CSV data (memory efficient)
            csv_records = []
            saved_count = 0
            skipped_count = 0

            # Calculate total frames for progress bar
            total_frames = int(self.video_processor.frame_count / (self.video_processor.fps / self.target_fps))

            for frame_data in tqdm(self.video_processor.extract_frames(self.target_fps), desc="Processing", unit=" frames", total=total_frames):
                # Get adjusted timestamp
                adjusted_timestamp = self.time_synchronizer.get_adjusted_timestamp(frame_data.timestamp)

                # Get GPS coordinates
                gps_point = self.gpx_parser.get_gps_at_time(adjusted_timestamp)

                if gps_point:
                    # Update to adjusted timestamp
                    frame_data.timestamp = adjusted_timestamp
                    frame_data.gps_point = gps_point

                    # Save image immediately (memory efficient)
                    filename = frame_data.get_filename()
                    output_path = self.images_dir / filename
                    ExifWriter.save_image_with_exif(frame_data, output_path, quality=self.jpeg_quality)

                    # Save record for CSV (image data not needed)
                    csv_records.append(
                        {
                            "timestamp": frame_data.timestamp.isoformat(),
                            "filename": filename,
                            "latitude": gps_point.latitude,
                            "longitude": gps_point.longitude,
                            "elevation": gps_point.elevation if gps_point.elevation else "",
                            "frame_number": frame_data.frame_number,
                        }
                    )

                    saved_count += 1
                else:
                    skipped_count += 1

            print("\nProcessing complete:")
            print(f"  Saved: {saved_count} images")
            print(f"  Skipped: {skipped_count} images (no GPS data)")

            # 3. CSV output
            self._export_csv_from_records(csv_records)

            print("\n" + "=" * 60)
            print("Processing Complete")
            print("=" * 60)
            print(f"Output directory: {self.output_dir}")
            print(f"Number of images: {saved_count}")
            print(f"JPEG quality: {self.jpeg_quality}")

        except KeyboardInterrupt:
            print("\n\nProcessing cancelled.")
            import sys

            sys.exit(0)

    def _export_csv_from_records(self, csv_records: List[dict]) -> None:
        """Export data in CSV format (from record list)"""
        print("\n" + "=" * 60)
        print("CSV File Output")
        print("=" * 60)

        csv_path = self.output_dir / "gps_data.csv"

        with open(csv_path, "w", newline="", encoding="utf-8") as csvfile:
            fieldnames = ["timestamp", "filename", "latitude", "longitude", "elevation", "frame_number"]

            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()

            for record in csv_records:
                writer.writerow(record)

        print(f"CSV file saved: {csv_path}")
        print(f"  Number of records: {len(csv_records)}")

    def get_summary(self) -> dict:
        """Get processing result summary"""
        return {
            "video_path": str(self.video_path),
            "gpx_path": str(self.gpx_path),
            "output_dir": str(self.output_dir),
            "target_fps": self.target_fps,
            "time_offset": self.time_synchronizer.get_offset(),
            "images_dir": str(self.images_dir),
        }
