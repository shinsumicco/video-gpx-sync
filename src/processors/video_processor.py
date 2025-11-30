"""Video processing class"""

import json
import subprocess
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Optional

import cv2

from ..models import FrameData


class VideoProcessor:
    """Class for processing MP4 videos, extracting frames and retrieving metadata"""

    def __init__(self, video_file_path: str, use_pyav: bool = True):
        """
        Initialize

        Args:
            video_file_path: Path to the video file
            use_pyav: Whether to use PyAV (default: True)
        """
        self.video_file_path = Path(video_file_path)
        self.capture: Optional[cv2.VideoCapture] = None
        self.fps: float = 0.0
        self.frame_count: int = 0
        self.duration: float = 0.0
        self.creation_time: Optional[datetime] = None
        self._lock = threading.Lock()  # Lock for thread safety
        self.use_pyav = use_pyav
        self._pyav_available = False

        # Check PyAV availability
        if self.use_pyav:
            try:
                import av  # noqa: F401

                self._pyav_available = True
                print("High-precision timestamp retrieval: Using PyAV")
            except ImportError:
                self._pyav_available = False
                print("High-precision timestamp retrieval: PyAV not installed (using OpenCV)")

        self._validate_and_load()

    def _validate_and_load(self) -> None:
        """Validate video file and load metadata"""
        if not self.video_file_path.exists():
            raise FileNotFoundError(f"Video file not found: {self.video_file_path}")

        # Open video with OpenCV
        self.capture = cv2.VideoCapture(str(self.video_file_path))

        if not self.capture.isOpened():
            raise ValueError(f"Cannot open video file: {self.video_file_path}")

        # Get basic metadata
        self.fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.frame_count = int(self.capture.get(cv2.CAP_PROP_FRAME_COUNT))
        self.duration = self.frame_count / self.fps if self.fps > 0 else 0

        print("Video information:")
        print(f"  FPS: {self.fps}")
        print(f"  Total frames: {self.frame_count}")
        print(f"  Duration: {self.duration:.2f} seconds")

        # Get recording start time
        self.creation_time = self._extract_creation_time()

        if self.creation_time:
            print(f"  Recording start time: {self.creation_time.isoformat()}")
        else:
            print("  Recording start time: Could not retrieve from metadata")

    def _extract_creation_time(self) -> Optional[datetime]:
        """
        Get video recording start time using ffprobe

        Returns:
            Recording start time (None if not available)
        """
        try:
            # Execute ffprobe command
            cmd = [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_entries",
                "format_tags=creation_time",
                str(self.video_file_path),
            ]

            result = subprocess.run(cmd, capture_output=True, text=True, check=True)

            # Parse JSON result
            data = json.loads(result.stdout)

            # Get creation_time
            creation_time_str = data.get("format", {}).get("tags", {}).get("creation_time")

            if creation_time_str:
                # Parse ISO 8601 format
                return datetime.fromisoformat(creation_time_str.replace("Z", "+00:00"))

        except (subprocess.CalledProcessError, json.JSONDecodeError, FileNotFoundError) as e:
            print(f"  Warning: Failed to retrieve metadata with ffprobe: {e}")

        return None

    def get_creation_time(self) -> Optional[datetime]:
        """
        Get recording start time

        Returns:
            Recording start time (None if not available)
        """
        return self.creation_time

    def set_creation_time(self, creation_time: datetime) -> None:
        """
        Manually set recording start time

        Args:
            creation_time: Recording start time
        """
        self.creation_time = creation_time
        print(f"Manually set recording start time: {creation_time.isoformat()}")

    def get_frame_timestamp(self, frame_number: int) -> datetime:
        """
        Calculate timestamp for specified frame number

        Args:
            frame_number: Frame number (0-based)

        Returns:
            Timestamp
        """
        if self.creation_time is None:
            raise ValueError("Recording start time is not set")

        # Calculate elapsed seconds from frame number
        elapsed_seconds = frame_number / self.fps

        return self.creation_time + timedelta(seconds=elapsed_seconds)

    def extract_frames(self, target_fps: float) -> Iterator[FrameData]:
        """
        Extract frames at specified FPS (PyAV preferred, fallback to OpenCV)

        Args:
            target_fps: FPS to extract (e.g., 1.0 for 1 frame per second)

        Yields:
            FrameData object
        """
        if self.creation_time is None:
            raise ValueError("Recording start time is not set")

        # Use high-precision extraction if PyAV is available
        if self._pyav_available:
            yield from self._extract_frames_pyav(target_fps)
        else:
            yield from self._extract_frames_opencv(target_fps)

    def _extract_frames_pyav(self, target_fps: float) -> Iterator[FrameData]:
        """
        High-precision frame extraction using PyAV

        Args:
            target_fps: FPS to extract

        Yields:
            FrameData object
        """
        import av

        # Calculate frame interval
        frame_interval = int(self.fps / target_fps)
        if frame_interval < 1:
            frame_interval = 1

        print(f"\nStarting frame extraction (using PyAV, every {frame_interval} frames)")

        container = av.open(str(self.video_file_path))
        video_stream = container.streams.video[0]

        frame_count = 0
        extracted_count = 0

        for packet in container.demux(video_stream):
            for frame in packet.decode():
                # Process only frames at specified interval
                if frame_count % frame_interval == 0:
                    # Get high-precision timestamp from PTS
                    if self.creation_time is None or video_stream.time_base is None:
                        continue
                    pts_seconds = float(frame.pts * video_stream.time_base)
                    timestamp = self.creation_time + timedelta(seconds=pts_seconds)

                    # Convert AV frame to NumPy array (BGR format)
                    img = frame.to_ndarray(format="bgr24")  # type: ignore

                    frame_data = FrameData(frame_number=frame_count, timestamp=timestamp, image=img, gps_point=None)

                    extracted_count += 1
                    yield frame_data

                frame_count += 1

        container.close()
        print(f"Frame extraction complete ({extracted_count} frames, using PyAV)")

    def _extract_frames_opencv(self, target_fps: float) -> Iterator[FrameData]:
        """
        Frame extraction using OpenCV (fallback)

        Args:
            target_fps: FPS to extract

        Yields:
            FrameData object
        """
        if self.capture is None:
            raise ValueError("Video is not loaded")

        # Calculate frame interval
        frame_interval = int(self.fps / target_fps)

        if frame_interval < 1:
            frame_interval = 1

        print(f"\nStarting frame extraction (using OpenCV, every {frame_interval} frames)")

        # Reset video to beginning
        self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)

        frame_number = 0
        extracted_count = 0

        while True:
            ret, frame = self.capture.read()

            if not ret:
                break

            # Process only frames at specified interval
            if frame_number % frame_interval == 0:
                # Calculate accurate timestamp
                # Use OpenCV's PTS (Presentation Time Stamp) to improve accuracy
                pts_ms = self.capture.get(cv2.CAP_PROP_POS_MSEC)
                timestamp: datetime

                if pts_ms > 0 and self.creation_time is not None:
                    # Use PTS if valid
                    timestamp = self.creation_time + timedelta(milliseconds=pts_ms)
                else:
                    # Calculate from frame number if PTS is invalid
                    timestamp = self.get_frame_timestamp(frame_number)

                frame_data = FrameData(frame_number=frame_number, timestamp=timestamp, image=frame, gps_point=None)  # GPS info set later

                extracted_count += 1
                yield frame_data

            frame_number += 1

        print(f"Frame extraction complete ({extracted_count} frames)")

    def get_frame_at_number(self, frame_number: int) -> Optional[FrameData]:
        """
        Get frame at specified frame number

        Args:
            frame_number: Frame number

        Returns:
            FrameData object (None if not available)
        """
        with self._lock:  # Thread-safe
            if self.capture is None:
                raise ValueError("Video is not loaded")

            if frame_number < 0 or frame_number >= self.frame_count:
                return None

            # Seek to specified frame
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ret, frame = self.capture.read()

            if not ret or frame is None:
                return None

            timestamp = self.get_frame_timestamp(frame_number)

            return FrameData(frame_number=frame_number, timestamp=timestamp, image=frame.copy(), gps_point=None)  # Return copy

    def __del__(self):
        """Destructor: Release resources"""
        if self.capture is not None:
            self.capture.release()
