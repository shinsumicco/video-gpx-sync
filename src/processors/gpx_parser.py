"""GPX file processing class"""

import xml.etree.ElementTree as ET
from bisect import bisect_left
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from ..models import GPSPoint


class GPXParser:
    """Class for parsing GPX files and managing GPS coordinate points"""

    # GPX namespace
    NAMESPACES = {"gpx": "http://www.topografix.com/GPX/1/1", "gpx10": "http://www.topografix.com/GPX/1/0"}

    def __init__(self, gpx_file_path: str):
        """
        Initialize

        Args:
            gpx_file_path: Path to GPX file
        """
        self.gpx_file_path = Path(gpx_file_path)
        self.gps_points: List[GPSPoint] = []
        self._load_gpx()

    def _load_gpx(self) -> None:
        """Load GPX file and build GPS coordinate point list"""
        if not self.gpx_file_path.exists():
            raise FileNotFoundError(f"GPX file not found: {self.gpx_file_path}")

        tree = ET.parse(self.gpx_file_path)
        root = tree.getroot()

        # Auto-detect namespace
        namespace = self._detect_namespace(root)

        # Extract track points
        trkpts = root.findall(f".//{{{namespace}}}trkpt")

        if not trkpts:
            raise ValueError("No track points found in GPX file")

        for trkpt in trkpts:
            lat_str = trkpt.get("lat")
            lon_str = trkpt.get("lon")
            if lat_str is None or lon_str is None:
                continue
            lat = float(lat_str)
            lon = float(lon_str)

            # Get timestamp
            time_elem = trkpt.find(f"{{{namespace}}}time")
            if time_elem is None or time_elem.text is None:
                continue

            timestamp = self._parse_timestamp(time_elem.text)

            # Get elevation (optional)
            ele_elem = trkpt.find(f"{{{namespace}}}ele")
            elevation = float(ele_elem.text) if ele_elem is not None and ele_elem.text else None

            gps_point = GPSPoint(latitude=lat, longitude=lon, timestamp=timestamp, elevation=elevation)
            self.gps_points.append(gps_point)

        # Sort by timestamp
        self.gps_points.sort(key=lambda p: p.timestamp)

        print(f"Loaded {len(self.gps_points)} GPS coordinate points from GPX file")

    def _detect_namespace(self, root: ET.Element) -> str:
        """Detect GPX file namespace"""
        # Extract namespace from root element tag
        if root.tag.startswith("{"):
            return root.tag.split("}")[0].strip("{")
        # Empty string if no namespace
        return ""

    def _parse_timestamp(self, time_str: str) -> datetime:
        """Parse ISO 8601 format timestamp"""
        # Support common formats
        formats = [
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%dT%H:%M:%S.%f%z",
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(time_str, fmt)
                # Treat as UTC if no timezone info
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                continue

        # Fallback: Parse with ISO format
        try:
            dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
            # Treat as UTC if no timezone info
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception as e:
            raise ValueError(f"Failed to parse timestamp: {time_str}") from e

    def get_gps_at_time(self, target_time: datetime) -> Optional[GPSPoint]:
        """
        Get GPS coordinate point closest to specified time (linear interpolation)

        Args:
            target_time: Target time

        Returns:
            GPS coordinate point (None if not found)
        """
        if not self.gps_points:
            return None

        # Find the two closest points
        timestamps = [p.timestamp for p in self.gps_points]
        idx = bisect_left(timestamps, target_time)

        # Out of range check
        if idx == 0:
            return self.gps_points[0]
        if idx >= len(self.gps_points):
            return self.gps_points[-1]

        # Get before and after points
        point_before = self.gps_points[idx - 1]
        point_after = self.gps_points[idx]

        # Linear interpolation
        time_before = point_before.timestamp
        time_after = point_after.timestamp
        time_diff = (time_after - time_before).total_seconds()

        if time_diff == 0:
            return point_before

        # Interpolation coefficient (0.0 ~ 1.0)
        ratio = (target_time - time_before).total_seconds() / time_diff

        # Interpolate latitude/longitude
        lat = point_before.latitude + (point_after.latitude - point_before.latitude) * ratio
        lon = point_before.longitude + (point_after.longitude - point_before.longitude) * ratio

        # Interpolate elevation (only if both points have elevation)
        elevation = None
        if point_before.elevation is not None and point_after.elevation is not None:
            elevation = point_before.elevation + (point_after.elevation - point_before.elevation) * ratio

        return GPSPoint(latitude=lat, longitude=lon, timestamp=target_time, elevation=elevation)

    def get_time_range(self) -> tuple[datetime, datetime]:
        """
        Get time range of GPS coordinate points

        Returns:
            Tuple of (start time, end time)
        """
        if not self.gps_points:
            raise ValueError("No GPS coordinate points exist")

        return self.gps_points[0].timestamp, self.gps_points[-1].timestamp
