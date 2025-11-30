"""GPS coordinate point data model"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class GPSPoint:
    """Data class representing a GPS coordinate point"""

    latitude: float  # Latitude
    longitude: float  # Longitude
    timestamp: datetime  # Timestamp
    elevation: Optional[float] = None  # Elevation (optional)

    def __str__(self) -> str:
        """String representation"""
        elev_str = f", Elevation: {self.elevation:.1f}m" if self.elevation else ""
        return f"Lat: {self.latitude:.6f}, " f"Lon: {self.longitude:.6f}, " f"Time: {self.timestamp.isoformat()}" f"{elev_str}"

    def to_dict(self) -> dict:
        """Convert to dictionary format"""
        return {
            "latitude": self.latitude,
            "longitude": self.longitude,
            "timestamp": self.timestamp.isoformat(),
            "elevation": self.elevation,
        }
