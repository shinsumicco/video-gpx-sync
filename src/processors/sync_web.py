"""Browser-based synchronization verification UI"""

import base64
import threading
import time
import webbrowser
from datetime import timedelta
from io import BytesIO

import cv2
from flask import Flask, jsonify, render_template_string, request
from PIL import Image

from .gpx_parser import GPXParser
from .video_processor import VideoProcessor

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Video-GPS Sync Verification</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f0f0f0;
            padding: 20px;
        }
        .container {
            max-width: 1600px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            text-align: center;
        }
        .header h1 {
            font-size: 28px;
            margin-bottom: 5px;
        }
        .header p {
            font-size: 14px;
            opacity: 0.9;
        }
        .content {
            display: grid;
            grid-template-columns: 2fr 1fr;
            gap: 20px;
            padding: 20px;
        }
        .video-panel {
            display: flex;
            flex-direction: column;
        }
        .video-container {
            background: #000;
            border-radius: 8px;
            overflow: hidden;
            margin-bottom: 15px;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 500px;
            position: relative;
        }
        .video-container img {
            max-width: 100%;
            max-height: 600px;
            display: block;
            transition: opacity 0.15s ease-in-out;  /* Smooth opacity transition */
        }
        .controls {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
        }
        .control-group {
            margin-bottom: 15px;
        }
        .control-group label {
            display: block;
            font-weight: 600;
            margin-bottom: 8px;
            color: #333;
        }
        input[type="range"] {
            width: 100%;
            height: 8px;
            border-radius: 5px;
            background: #ddd;
            outline: none;
            -webkit-appearance: none;
        }
        input[type="range"]::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 20px;
            height: 20px;
            border-radius: 50%;
            background: #667eea;
            cursor: pointer;
        }
        input[type="range"]::-moz-range-thumb {
            width: 20px;
            height: 20px;
            border-radius: 50%;
            background: #667eea;
            cursor: pointer;
        }
        .frame-info {
            display: flex;
            justify-content: space-between;
            font-size: 14px;
            color: #666;
            margin-top: 5px;
        }
        .info-panel {
            display: flex;
            flex-direction: column;
            gap: 15px;
        }
        .info-card {
            background: #f8f9fa;
            border-radius: 8px;
            padding: 15px;
        }
        .info-card h3 {
            color: #667eea;
            margin-bottom: 12px;
            font-size: 18px;
            border-bottom: 2px solid #667eea;
            padding-bottom: 8px;
        }
        .info-row {
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #e0e0e0;
        }
        .info-row:last-child {
            border-bottom: none;
        }
        .info-label {
            font-weight: 600;
            color: #555;
        }
        .info-value {
            color: #333;
            font-family: 'Courier New', monospace;
        }
        .offset-controls {
            display: flex;
            gap: 10px;
            align-items: center;
            margin-top: 10px;
        }
        input[type="number"] {
            flex: 1;
            padding: 8px;
            border: 2px solid #ddd;
            border-radius: 5px;
            font-size: 14px;
        }
        button {
            padding: 10px 20px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.3s;
        }
        .btn-primary {
            background: #667eea;
            color: white;
        }
        .btn-primary:hover {
            background: #5568d3;
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(102, 126, 234, 0.4);
        }
        .btn-secondary {
            background: #6c757d;
            color: white;
            font-size: 12px;
            padding: 6px 12px;
        }
        .btn-secondary:hover {
            background: #5a6268;
        }
        .btn-success {
            background: #28a745;
            color: white;
            width: 100%;
            margin-top: 10px;
            font-size: 16px;
        }
        .btn-success:hover {
            background: #218838;
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(40, 167, 69, 0.4);
        }
        .quick-adjust {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 5px;
            margin-top: 10px;
        }
        #map {
            height: 300px;
            border-radius: 8px;
            margin-top: 10px;
        }
        .help-text {
            font-size: 12px;
            color: #666;
            font-style: italic;
            margin-top: 5px;
        }
        .loading {
            text-align: center;
            color: #667eea;
            font-size: 14px;
            padding: 10px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎥 Video-GPS Sync Verification</h1>
            <p>Video frame and GPS information synchronization verification tool</p>
        </div>

        <div class="content">
            <div class="video-panel">
                <div class="video-container">
                    <img id="frameImage" src="" alt="Video Frame">
                </div>

                <div class="controls">
                    <div class="control-group">
                        <label for="frameSeeker">Frame Selection</label>
                        <input type="range" id="frameSeeker" min="0" max="{{ max_frame }}" value="0" step="1">
                        <div class="frame-info">
                            <span>Frame: <strong id="currentFrame">0</strong></span>
                            <span>Total Frames: <strong>{{ max_frame }}</strong></span>
                        </div>
                    </div>
                </div>
            </div>

            <div class="info-panel">
                <div class="info-card">
                    <h3>📍 GPS Information</h3>
                    <div class="info-row">
                        <span class="info-label">Timestamp</span>
                        <span class="info-value" id="timestamp">--</span>
                    </div>
                    <div class="info-row">
                        <span class="info-label">Latitude</span>
                        <span class="info-value" id="latitude">--</span>
                    </div>
                    <div class="info-row">
                        <span class="info-label">Longitude</span>
                        <span class="info-value" id="longitude">--</span>
                    </div>
                    <div class="info-row">
                        <span class="info-label">Elevation</span>
                        <span class="info-value" id="elevation">--</span>
                    </div>
                </div>

                <div class="info-card">
                    <h3>⏱️ Offset Adjustment</h3>
                    <p class="help-text">Positive: video behind GPS / Negative: video ahead of GPS</p>
                    <div class="offset-controls">
                        <input type="number" id="offsetInput" value="0" step="0.1">
                        <button class="btn-primary" onclick="applyOffset()">Apply</button>
                    </div>
                    <div class="quick-adjust">
                        <button class="btn-secondary" onclick="adjustOffset(-60)">-60s</button>
                        <button class="btn-secondary" onclick="adjustOffset(-10)">-10s</button>
                        <button class="btn-secondary" onclick="adjustOffset(-1)">-1s</button>
                        <button class="btn-secondary" onclick="adjustOffset(1)">+1s</button>
                        <button class="btn-secondary" onclick="adjustOffset(10)">+10s</button>
                        <button class="btn-secondary" onclick="adjustOffset(60)">+60s</button>
                    </div>
                </div>

                <div class="info-card">
                    <h3>🗺️ Map</h3>
                    <div id="map"></div>
                </div>

                <button class="btn-success" onclick="confirmSync()">✓ Confirm Sync</button>
            </div>
        </div>
    </div>

    <script>
        let currentOffset = 0;
        let map = null;
        let marker = null;
        let updateTimeout = null;  // For debouncing
        let isLoading = false;      // Loading state
        let abortController = null; // For cancelling requests

        // Initialize map
        function initMap() {
            map = L.map('map').setView([35.6812, 139.7671], 13);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '&copy; OpenStreetMap contributors'
            }).addTo(map);
        }

        // Update frame with debouncing
        function updateFrame() {
            // Update frame number immediately for responsive UI
            const frameNumber = document.getElementById('frameSeeker').value;
            document.getElementById('currentFrame').textContent = frameNumber;

            // Cancel previous timeout
            if (updateTimeout) {
                clearTimeout(updateTimeout);
            }

            // Debounce: wait 150ms after user stops moving seek bar
            updateTimeout = setTimeout(() => {
                fetchFrame();
            }, 150);
        }

        // Fetch frame immediately (used for offset buttons)
        function updateFrameImmediate() {
            if (updateTimeout) {
                clearTimeout(updateTimeout);
            }
            fetchFrame();
        }

        // Actual frame fetching logic
        function fetchFrame() {
            const frameNumber = document.getElementById('frameSeeker').value;

            // Cancel previous request if still pending
            if (abortController) {
                abortController.abort();
            }

            // Create new abort controller
            abortController = new AbortController();

            // Show loading state
            if (!isLoading) {
                isLoading = true;
                document.getElementById('frameImage').style.opacity = '0.5';
            }

            fetch(`/get_frame?frame=${frameNumber}&offset=${currentOffset}`, {
                signal: abortController.signal
            })
                .then(response => response.json())
                .then(data => {
                    // Update image
                    document.getElementById('frameImage').src = 'data:image/jpeg;base64,' + data.image;
                    document.getElementById('frameImage').style.opacity = '1';
                    isLoading = false;

                    // Update GPS information
                    document.getElementById('timestamp').textContent = data.timestamp || '--';
                    document.getElementById('latitude').textContent = data.latitude || '--';
                    document.getElementById('longitude').textContent = data.longitude || '--';
                    document.getElementById('elevation').textContent = data.elevation || '--';

                    // Update map
                    if (data.latitude && data.longitude && map) {
                        const lat = parseFloat(data.latitude);
                        const lon = parseFloat(data.longitude);

                        if (marker) {
                            marker.setLatLng([lat, lon]);
                        } else {
                            marker = L.marker([lat, lon]).addTo(map);
                        }
                        map.setView([lat, lon], 16);
                    }
                })
                .catch(error => {
                    if (error.name !== 'AbortError') {
                        console.error('Error fetching frame:', error);
                        document.getElementById('frameImage').style.opacity = '1';
                        isLoading = false;
                    }
                });
        }

        // Adjust offset
        function adjustOffset(delta) {
            currentOffset += delta;
            document.getElementById('offsetInput').value = currentOffset;
            updateFrameImmediate();  // Use immediate update for button clicks
        }

        // Apply offset
        function applyOffset() {
            currentOffset = parseFloat(document.getElementById('offsetInput').value);
            updateFrameImmediate();  // Use immediate update for button clicks
        }

        // Confirm synchronization
        function confirmSync() {
            fetch('/confirm', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({offset: currentOffset})
            }).then(response => {
                if (response.ok) {
                    alert('Synchronization confirmed!');
                    window.close();
                }
            });
        }

        // Event listeners
        document.getElementById('frameSeeker').addEventListener('input', updateFrame);

        // Initialize
        window.onload = function() {
            initMap();
            updateFrame();
        };
    </script>
</body>
</html>
"""


class SyncVerificationWeb:
    """Browser-based synchronization verification UI"""

    def __init__(self, video_processor: VideoProcessor, gpx_parser: GPXParser, initial_offset: float = 0.0):
        self.video_processor = video_processor
        self.gpx_parser = gpx_parser
        self.time_offset = initial_offset
        self.confirmed = False
        self.app = Flask(__name__)
        self.frame_lock = threading.Lock()  # Lock for frame retrieval
        self.shutdown_flag = False  # Shutdown flag
        self._setup_routes()

    def _setup_routes(self):
        """Set up Flask routes"""

        @self.app.route("/")
        def index():
            return render_template_string(HTML_TEMPLATE, max_frame=self.video_processor.frame_count - 1)

        @self.app.route("/get_frame")
        def get_frame():
            frame_number = int(request.args.get("frame", 0))
            offset = float(request.args.get("offset", 0))

            # Acquire lock and get frame
            with self.frame_lock:
                # Get frame
                frame_data = self.video_processor.get_frame_at_number(frame_number)

                if frame_data is None:
                    return jsonify({"error": "Frame not found"})

                # Copy image (release OpenCV object early)
                frame_copy = frame_data.image.copy()
                timestamp = frame_data.timestamp

            # Apply offset
            adjusted_timestamp = timestamp + timedelta(seconds=offset)

            # Get GPS information
            gps_point = self.gpx_parser.get_gps_at_time(adjusted_timestamp)

            # Encode image as Base64
            frame_rgb = cv2.cvtColor(frame_copy, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(frame_rgb)

            # Resize for faster transmission
            max_width = 800  # Reduced from 1000 for faster processing
            if pil_image.width > max_width:
                ratio = max_width / pil_image.width
                new_height = int(pil_image.height * ratio)
                # Use BILINEAR instead of LANCZOS for faster processing
                pil_image = pil_image.resize((max_width, new_height), Image.Resampling.BILINEAR)

            buffer = BytesIO()
            # Reduced quality from 85 to 70 for faster encoding and smaller size
            pil_image.save(buffer, format="JPEG", quality=70, optimize=False)
            img_str = base64.b64encode(buffer.getvalue()).decode()

            # Response
            response = {
                "image": img_str,
                "timestamp": adjusted_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "latitude": f"{gps_point.latitude:.6f}" if gps_point else None,
                "longitude": f"{gps_point.longitude:.6f}" if gps_point else None,
                "elevation": f"{gps_point.elevation:.1f}m" if gps_point and gps_point.elevation else None,
            }

            return jsonify(response)

        @self.app.route("/confirm", methods=["POST"])
        def confirm():
            data = request.json
            self.time_offset = data["offset"]
            self.confirmed = True
            self.shutdown_flag = True

            # Shutdown server in separate thread
            def shutdown_server():
                time.sleep(0.5)  # Allow time to return response
                # Generate KeyboardInterrupt to stop Flask
                import _thread

                _thread.interrupt_main()

            threading.Thread(target=shutdown_server, daemon=True).start()

            return jsonify({"status": "ok"})

    def run(self, port=5000) -> tuple[bool, float]:
        """
        Start web server and display UI

        Returns:
            Tuple of (confirmed, final offset value)
        """
        # Automatically open browser
        url = f"http://localhost:{port}"
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()

        print("\nIf the browser doesn't open automatically, please access the following URL:")
        print(f"  {url}")
        print("\nOnce synchronization verification is complete, click the 'Confirm Sync' button in the browser.\n")

        try:
            # Start Flask server
            self.app.run(port=port, debug=False, use_reloader=False, threaded=False)
        except (KeyboardInterrupt, SystemExit):
            # Check if confirm button was pressed
            if not self.shutdown_flag:
                # User interrupted with Ctrl+C
                self.confirmed = False

        return self.confirmed, self.time_offset
