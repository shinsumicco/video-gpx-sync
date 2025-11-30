"""EXIF processing class"""

from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import piexif
from PIL import Image
from PIL.ExifTags import TAGS

from ..models import FrameData, GPSPoint


class ExifWriter:
    """Class for adding EXIF information (GPS info and capture time) to images"""

    @staticmethod
    def _convert_to_degrees(value: float) -> tuple:
        """
        Convert degrees to EXIF format (degrees, minutes, seconds)

        Args:
            value: Degrees (e.g., 35.681236)

        Returns:
            ((degrees_num, degrees_denom), (minutes_num, minutes_denom), (seconds_num, seconds_denom))
        """
        abs_value = abs(value)
        degrees = int(abs_value)
        minutes_float = (abs_value - degrees) * 60
        minutes = int(minutes_float)
        seconds_float = (minutes_float - minutes) * 60
        seconds = int(seconds_float * 10000)  # Multiply by 10000 for high precision

        return ((degrees, 1), (minutes, 1), (seconds, 10000))

    @staticmethod
    def _get_lat_lon_ref(latitude: float, longitude: float) -> tuple[str, str]:
        """
        Get latitude/longitude direction references

        Args:
            latitude: Latitude
            longitude: Longitude

        Returns:
            Tuple of (latitude reference, longitude reference)
        """
        lat_ref = "N" if latitude >= 0 else "S"
        lon_ref = "E" if longitude >= 0 else "W"

        return lat_ref, lon_ref

    @staticmethod
    def _create_exif_dict(gps_point: GPSPoint, timestamp: datetime) -> dict:
        """
        Create EXIF dictionary

        Args:
            gps_point: GPS coordinate point
            timestamp: Timestamp

        Returns:
            EXIF dictionary
        """
        # Build GPS information
        lat_deg = ExifWriter._convert_to_degrees(gps_point.latitude)
        lon_deg = ExifWriter._convert_to_degrees(gps_point.longitude)
        lat_ref, lon_ref = ExifWriter._get_lat_lon_ref(gps_point.latitude, gps_point.longitude)

        gps_ifd = {
            piexif.GPSIFD.GPSLatitudeRef: lat_ref,
            piexif.GPSIFD.GPSLatitude: lat_deg,
            piexif.GPSIFD.GPSLongitudeRef: lon_ref,
            piexif.GPSIFD.GPSLongitude: lon_deg,
        }

        # Add elevation (if exists)
        if gps_point.elevation is not None:
            altitude = abs(gps_point.elevation)
            altitude_ref = 0 if gps_point.elevation >= 0 else 1  # 0=above sea level, 1=below sea level

            gps_ifd[piexif.GPSIFD.GPSAltitude] = (int(altitude * 100), 100)
            gps_ifd[piexif.GPSIFD.GPSAltitudeRef] = altitude_ref  # type: ignore

        # Convert timestamp to EXIF format
        exif_datetime = timestamp.strftime("%Y:%m:%d %H:%M:%S")

        # 0th IFD (basic information)
        zeroth_ifd = {
            piexif.ImageIFD.DateTime: exif_datetime,
            piexif.ImageIFD.Software: "Video-GPX Sync Tool v1.0",
        }

        # Exif IFD (extended information)
        exif_ifd = {
            piexif.ExifIFD.DateTimeOriginal: exif_datetime,
            piexif.ExifIFD.DateTimeDigitized: exif_datetime,
        }

        # Build EXIF dictionary
        exif_dict = {
            "0th": zeroth_ifd,
            "Exif": exif_ifd,
            "GPS": gps_ifd,
        }

        return exif_dict

    @staticmethod
    def save_image_with_exif(frame_data: FrameData, output_path: Path, quality: int = 100) -> None:
        """
        Save image with EXIF information

        Args:
            frame_data: Frame data
            output_path: Output path
            quality: JPEG quality (1-100, default: 100=highest quality)
        """
        if frame_data.gps_point is None:
            raise ValueError("GPS information is not set")

        # Convert OpenCV image to PIL (BGR → RGB)
        image_rgb = cv2.cvtColor(frame_data.image, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(image_rgb)

        # Create EXIF dictionary
        exif_dict = ExifWriter._create_exif_dict(frame_data.gps_point, frame_data.timestamp)

        # Convert to EXIF bytes
        exif_bytes = piexif.dump(exif_dict)

        # Save image
        pil_image.save(str(output_path), "JPEG", quality=quality, exif=exif_bytes)

    @staticmethod
    def read_exif_info(image_path: Path) -> Optional[dict]:
        """
        Read EXIF information from image (for debugging)

        Args:
            image_path: Image file path

        Returns:
            Dictionary of EXIF information (None if not exists)
        """
        try:
            image = Image.open(image_path)
            # Ignore type checking when using PIL's internal method
            exif_data = getattr(image, "_getexif", lambda: None)()  # type: ignore

            if exif_data is None:
                return None

            exif_info = {}

            for tag_id, value in exif_data.items():
                tag = TAGS.get(tag_id, tag_id)
                exif_info[tag] = value

            return exif_info

        except Exception as e:
            print(f"EXIF read error: {e}")
            return None
