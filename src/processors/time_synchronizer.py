"""Time synchronization class"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import cv2

from ..models import FrameData, GPSPoint
from .gpx_parser import GPXParser
from .sync_web import SyncVerificationWeb
from .video_processor import VideoProcessor


class TimeSynchronizer:
    """Class for synchronizing video and GPS log time"""

    def __init__(self, video_processor: VideoProcessor, gpx_parser: GPXParser):
        """
        Initialize

        Args:
            video_processor: Video processor class instance
            gpx_parser: GPX parser class instance
        """
        self.video_processor = video_processor
        self.gpx_parser = gpx_parser
        self.time_offset: float = 0.0  # Offset in seconds

    def initial_sync(self) -> bool:
        """
        Initial synchronization: perform simple synchronization based on video recording start time

        Returns:
            True if synchronization successful
        """
        creation_time = self.video_processor.get_creation_time()

        if creation_time is None:
            print("\nWarning: Could not retrieve video recording start time.")
            print("Please manually enter the recording start time.")

            # Prompt user to enter recording start time
            while True:
                time_str = input("Recording start time (ISO 8601 format, e.g.: 2025-11-30T10:30:00): ").strip()

                try:
                    creation_time = datetime.fromisoformat(time_str)
                    # Treat as UTC if no timezone info
                    if creation_time.tzinfo is None:
                        creation_time = creation_time.replace(tzinfo=timezone.utc)
                    self.video_processor.set_creation_time(creation_time)
                    break
                except ValueError:
                    print("Invalid format. Please try again.")

        # Check GPS log time range
        gps_start, gps_end = self.gpx_parser.get_time_range()

        print("\nInitial synchronization:")
        print(f"  Video recording start time: {creation_time.isoformat()}")
        print(f"  GPS log start time: {gps_start.isoformat()}")
        print(f"  GPS log end time: {gps_end.isoformat()}")

        # Check if time is within range
        video_end = creation_time + timedelta(seconds=self.video_processor.duration)

        if creation_time < gps_start or video_end > gps_end:
            print("\nWarning: Video time range is outside GPS log range.")
            print(f"  Video: {creation_time.isoformat()} ~ {video_end.isoformat()}")
            print(f"  GPS: {gps_start.isoformat()} ~ {gps_end.isoformat()}")

        return True

    def verify_sync(self) -> bool:
        """
        Synchronization verification: present sample frames and GPS coordinates to user for confirmation

        Returns:
            True if synchronization confirmed, False if adjustment needed
        """
        print("\n" + "=" * 60)
        print("Synchronization Verification")
        print("=" * 60)
        print("Displaying frame images. Press any key to close the image window.")

        # Get sample frames (at 10%, 50%, 90% position in video)
        sample_positions = [0.1, 0.5, 0.9]

        for pos in sample_positions:
            frame_number = int(self.video_processor.frame_count * pos)
            frame_data = self.video_processor.get_frame_at_number(frame_number)

            if frame_data is None:
                continue

            # Timestamp with offset applied
            adjusted_timestamp = frame_data.timestamp + timedelta(seconds=self.time_offset)

            # Get GPS coordinates
            gps_point = self.gpx_parser.get_gps_at_time(adjusted_timestamp)

            print(f"\nSample {int(pos*100)}%:")
            print(f"  Frame number: {frame_data.frame_number}")
            print(f"  Timestamp: {adjusted_timestamp.isoformat()}")

            if gps_point:
                print(f"  Latitude: {gps_point.latitude:.6f}")
                print(f"  Longitude: {gps_point.longitude:.6f}")
                if gps_point.elevation:
                    print(f"  Elevation: {gps_point.elevation:.1f}m")
            else:
                print("  GPS information: Not available")

            # Display frame image
            self._display_frame(frame_data, gps_point, adjusted_timestamp, int(pos * 100))

        print("\n" + "-" * 60)

        # User confirmation
        while True:
            response = input("Are the above latitude and longitude correct? (y/n): ").strip().lower()

            if response == "y":
                print("Synchronization confirmed.")
                return True
            elif response == "n":
                return False
            else:
                print("Please enter 'y' or 'n'.")

    def adjust_offset(self) -> None:
        """Offset adjustment: allow user to enter offset value"""
        print("\n" + "-" * 60)
        print("Offset Adjustment")
        print("-" * 60)
        print("Enter a positive value if video time is behind GPS log,")
        print("Enter a negative value if video time is ahead of GPS log.")
        print(f"Current offset: {self.time_offset} seconds")

        while True:
            offset_str = input("Enter offset adjustment value (seconds): ").strip()

            try:
                offset_delta = float(offset_str)
                self.time_offset += offset_delta
                print(f"Offset set to {self.time_offset} seconds.")
                break
            except ValueError:
                print("Invalid value. Please enter a number.")

    def interactive_sync(self) -> None:
        """
        Interactive synchronization process
        User confirms/adjusts synchronization using Web UI
        """
        # Initial synchronization
        if not self.initial_sync():
            return

        print("\n" + "=" * 60)
        print("Launching Web sync verification UI...")
        print("=" * 60)

        # Create and run Web UI
        web_ui = SyncVerificationWeb(self.video_processor, self.gpx_parser, self.time_offset)

        confirmed, final_offset = web_ui.run()

        if confirmed:
            self.time_offset = final_offset
            print("\nSynchronization confirmed.")
            print(f"Final offset: {self.time_offset} seconds")
        else:
            print("\nSynchronization cancelled.")
            print("Exiting program.")
            raise KeyboardInterrupt("User cancelled sync verification")

    def get_adjusted_timestamp(self, original_timestamp: datetime) -> datetime:
        """
        Get offset-adjusted timestamp

        Args:
            original_timestamp: Original timestamp

        Returns:
            Adjusted timestamp
        """
        return original_timestamp + timedelta(seconds=self.time_offset)

    def get_offset(self) -> float:
        """Get current offset value (seconds)"""
        return self.time_offset

    def _display_frame(self, frame_data: FrameData, gps_point: Optional[GPSPoint], timestamp: datetime, position_percent: int) -> None:
        """
        Display frame image (overlay GPS information)

        Args:
            frame_data: Frame data
            gps_point: GPS coordinate point
            timestamp: Timestamp
            position_percent: Position in video (%)
        """
        # Create copy of image
        display_image = frame_data.image.copy()

        # Get image size
        height, width = display_image.shape[:2]

        # Overlay information
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.7
        thickness = 2
        color = (0, 255, 0)  # Green
        bg_color = (0, 0, 0)  # Black (background)

        # Texts to display
        texts = [
            f"Position: {position_percent}%",
            f"Frame: {frame_data.frame_number}",
            f"Time: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
        ]

        if gps_point:
            texts.append(f"Lat: {gps_point.latitude:.6f}")
            texts.append(f"Lon: {gps_point.longitude:.6f}")
            if gps_point.elevation:
                texts.append(f"Ele: {gps_point.elevation:.1f}m")
        else:
            texts.append("GPS: No data")

        # Draw texts
        y_offset = 30
        for text in texts:
            # Get text size
            (text_width, text_height), baseline = cv2.getTextSize(text, font, font_scale, thickness)

            # Draw background rectangle
            cv2.rectangle(
                display_image,
                (10, y_offset - text_height - 5),
                (10 + text_width + 10, y_offset + baseline + 5),
                bg_color,
                -1,
            )

            # Draw text
            cv2.putText(display_image, text, (15, y_offset), font, font_scale, color, thickness)

            y_offset += text_height + baseline + 15

        # Display image (resize if too large)
        max_width = 1280
        max_height = 720

        if width > max_width or height > max_height:
            scale = min(max_width / width, max_height / height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            display_image = cv2.resize(display_image, (new_width, new_height))

        # Create and display window
        window_name = f"Frame Verification - {position_percent}%"
        cv2.imshow(window_name, display_image)

        print("  >> Image displayed. Press any key to proceed...")

        # Wait for key press
        cv2.waitKey(0)

        # Close window
        cv2.destroyWindow(window_name)
