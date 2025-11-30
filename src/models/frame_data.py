"""Frame data data model"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import numpy as np

from .gps_point import GPSPoint


@dataclass
class FrameData:
    """Data class for associating video frames with GPS information"""

    frame_number: int  # Frame number
    timestamp: datetime  # Timestamp
    image: np.ndarray  # Image data (NumPy array)
    gps_point: Optional[GPSPoint] = None  # GPS information

    def __str__(self) -> str:
        """String representation"""
        gps_str = str(self.gps_point) if self.gps_point else "No GPS info"
        return f"Frame {self.frame_number}: " f"{self.timestamp.isoformat()} - {gps_str}"

    def get_filename(self) -> str:
        """Generate ISO 8601 format filename (without hyphens/colons)"""
        return self.timestamp.strftime("%Y%m%dT%H%M%S") + ".jpg"
