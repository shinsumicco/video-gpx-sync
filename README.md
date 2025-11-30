# Video-GPX Sync Tool

A Python tool that synchronizes video files (MP4) with GPX logs (GPS logs) by timestamp and generates GPS-tagged images.

## Features

- **High-precision timestamp extraction** (PyAV: ±1μs precision, OpenCV: ±200ms precision)
- **Browser-based synchronization UI** (seekbar, OpenStreetMap display, real-time offset adjustment)
- Automatic time synchronization based on video recording start time
- Linear interpolation of GPS coordinates (accurate position estimation based on time)
- Image output with EXIF information (GPS coordinates, capture time)
- Metadata export to CSV file

## Requirements

- Python 3.8 or higher
- FFmpeg (for video metadata extraction)
- PyAV (optional, for high-precision timestamps)

### Installing FFmpeg

#### Windows
```powershell
# Using Chocolatey
choco install ffmpeg
# Or download from the official website
# https://ffmpeg.org/download.html
```

#### macOS
```bash
brew install ffmpeg
```

#### Linux
```bash
sudo apt-get install ffmpeg  # Debian/Ubuntu
sudo yum install ffmpeg      # CentOS/RHEL
```

## Installation

1. Clone the repository
```powershell
git clone <repository-url>
cd video-gpx-sync
```

2. Install dependencies (includes development tools)
```powershell
pip install -r requirements.txt
```

## Usage

### Basic Usage

```powershell
python main.py <video-file> <gpx-file> -o <output-directory> -f <fps>
```

### Examples

```powershell
# Extract 1 frame per second (default)
python main.py video.mp4 track.gpx -o output

# Extract 1 frame per 2 seconds (FPS=0.5)
python main.py video.mp4 track.gpx -o output -f 0.5

# Extract 2 frames per second (FPS=2.0)
python main.py video.mp4 track.gpx -o output -f 2.0

# Set JPEG quality to 95 (reduce file size)
python main.py video.mp4 track.gpx -o output -f 1.0 -q 95

# Run with JPEG quality 85 and FPS 2.0
python main.py video.mp4 track.gpx -o output -f 2.0 -q 85
```

### Command Line Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `video` | Input video file (MP4) | Required |
| `gpx` | Input GPX file | Required |
| `-o, --output-dir` | Output directory | `output` |
| `-f, --fps` | Frame extraction FPS | `1.0` |
| `-q, --quality` | JPEG save quality (1-100) | `100` |

## Processing Flow

1. **Load GPX File**
  - Extract GPS coordinate points from GPX file
  - Sort by timestamp
  - Verify time range

2. **Extract Video Metadata**
  - Get recording start time using FFmpeg
  - Extract FPS, total frames, duration, and other information
  - Use high-precision PTS (Presentation Timestamp) when PyAV is available

3. **Browser-based Synchronization UI**
  - Browser automatically opens with an interactive UI
  - Navigate video frames freely using the seekbar
  - Real-time GPS coordinate display on OpenStreetMap
  - Quick adjustment buttons for offset (±1s, ±10s, ±60s)
  - Direct input for custom offset values
  - Click "Confirm Sync" button to proceed to next step

4. **Frame Extraction and Synchronization**
  - Extract frames at specified FPS
  - PyAV mode: Calculate high-precision timestamp from frame PTS (±1μs)
  - OpenCV mode: Calculate from frame position (±200ms)
  - Get GPS coordinates via linear interpolation

5. **Save Images**
  - Save images in JPEG format (quality configurable)
  - Embed GPS coordinates and capture time in EXIF information
  - Filename in ISO 8601 format (e.g., `20251130T103045.jpg`)
  - Minimize memory usage with streaming processing

6. **CSV Export**
  - Export timestamp, filename, and GPS information to CSV
  - Available for post-processing and analysis

## Output Files

### Directory Structure

```
output/
├── images/
│   ├── 20251130T103000.jpg
│   ├── 20251130T103001.jpg
│   └── ...
└── gps_data.csv
```

### CSV Format

```csv
timestamp,filename,latitude,longitude,elevation,frame_number
2025-11-30T10:30:00,20251130T103000.jpg,35.681236,139.767125,45.2,0
2025-11-30T10:30:01,20251130T103001.jpg,35.681240,139.767130,45.5,30
...
```

## Developer Information

### Code Quality Tools

This project ensures code quality with the following tools:

```powershell
# Formatting (automatic code formatting)
python -m black .
python -m isort .

# Linting (style checking)
python -m flake8 src main.py

# Type checking
python -m mypy src main.py
```

### Running Format

A script is provided to run all code quality tools at once:

```powershell
.\format.ps1
```

This script executes the following in order:
1. `isort` - Organize import statements
2. `black` - Code formatting
3. `flake8` - Style checking
4. `mypy` - Type checking

To run individually:

```powershell
python -m isort .
python -m black .
python -m flake8 src main.py
python -m mypy src main.py
```

## Technical Specifications

### Timestamp Precision

- **PyAV mode**: Uses frame PTS (Presentation Timestamp), ±1μs precision
- **OpenCV mode**: Calculated from CAP_PROP_POS_MSEC or frame number, ±200ms precision
- **Automatic fallback**: Automatically uses OpenCV when PyAV is not installed

### EXIF Information

Output images include the following EXIF information:

- GPS coordinates (latitude, longitude, altitude)
- Capture timestamp (DateTimeOriginal, DateTimeDigitized)
- Software information (Video-GPX Sync Tool)

### GPS Coordinate Interpolation

- Estimate accurate coordinates based on time using linear interpolation
- Interpolate latitude, longitude, and elevation (if exists)
- Times outside GPS log range are treated as `None`

## License

MIT License
