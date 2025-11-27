# SQLMap Scanner Docker Container

This Docker container integrates the SQLMap tool for SQL injection vulnerability scanning.

## Prerequisites

- SQLMap source code located at: `/home/nayan/wipro_project/sqlmap-master`
- Docker installed and running

## Build Instructions

### Option 1: Using the Build Script (Recommended)

```bash
cd /home/nayan/wipro_project/cyber-watchtower-66/backend/sqlmap_scanner
chmod +x build.sh
./build.sh
```

### Option 2: Manual Build

```bash
cd /home/nayan/wipro_project/cyber-watchtower-66/backend/sqlmap_scanner

# Copy SQLMap source code into the build context
cp -r /home/nayan/wipro_project/sqlmap-master ./sqlmap-master

# Build the Docker image
docker build -t sqlmap-scanner:latest .

# Clean up the copied directory (optional)
rm -rf ./sqlmap-master
```

## How It Works

1. **Dockerfile** copies the entire SQLMap tool from `/home/nayan/wipro_project/sqlmap-master` into the Docker image at `/opt/sqlmap/`
2. The wrapper script (`sqlmap_wrapper.py`) executes SQLMap with aggressive scanning parameters
3. Results are written to mounted volume at `/output`

## SQLMap Location in Container

- **Host Location**: `/home/nayan/wipro_project/sqlmap-master`
- **Container Location**: `/opt/sqlmap/`
- **SQLMap Executable**: `/opt/sqlmap/sqlmap.py`

## Usage

```bash
# Run a scan
docker run -v /path/to/output:/output sqlmap-scanner:latest "http://example.com/page?id=1" "scan_123"

# Example with local output directory
docker run -v $(pwd)/output:/output sqlmap-scanner:latest "http://testphp.vulnweb.com/listproducts.php?cat=1" "test_scan"
```

## Scanner Configuration

The wrapper uses aggressive SQLMap settings:
- **Level**: 5 (maximum - tests all parameters)
- **Risk**: 3 (maximum - includes heavy query time-based tests)
- **Techniques**: BEUSTQ (all injection techniques)
  - B: Boolean-based blind
  - E: Error-based
  - U: Union query-based
  - S: Stacked queries
  - T: Time-based blind
  - Q: Inline queries
- **Threads**: 4 (parallel testing)
- **Timeout**: 30 seconds per request
- **Scan Timeout**: 10 minutes maximum

## Output Files

The scanner creates two files in the `/output` directory:

1. **`{scan_id}_results.json`** - Complete scan results
2. **`{scan_id}_progress.json`** - Real-time progress updates

## Integration with Backend

This container is called by the backend's Celery task in `backend/app/tasks/scan_tasks.py`:

```python
container = docker_service.run_scanner(
    scanner_type="sqlmap",
    target_url=target_url,
    scan_id=str(scan_id),
    output_dir=output_dir
)
```

## Troubleshooting

### Build Fails - SQLMap Not Found
```bash
# Verify SQLMap exists
ls -la /home/nayan/wipro_project/sqlmap-master

# Verify sqlmap.py is present
ls -la /home/nayan/wipro_project/sqlmap-master/sqlmap.py
```

### Container Fails to Run
```bash
# Check if image was built successfully
docker images | grep sqlmap-scanner

# Test the container
docker run sqlmap-scanner:latest --help
```

### SQLMap Errors in Container
```bash
# Run container interactively to debug
docker run -it --entrypoint /bin/bash sqlmap-scanner:latest

# Inside container, test SQLMap directly
python3 /opt/sqlmap/sqlmap.py --version
```

## Files Structure

```
sqlmap_scanner/
├── Dockerfile              # Docker image definition
├── sqlmap_wrapper.py       # Python wrapper for SQLMap
├── README.md              # This file
└── build.sh               # Build script (auto-copies SQLMap)
```

## Rebuilding After SQLMap Updates

If you update the SQLMap tool, rebuild the Docker image:

```bash
cd /home/nayan/wipro_project/cyber-watchtower-66/backend/sqlmap_scanner
./build.sh
```

## Notes

- The SQLMap directory (~50MB) is copied into the image during build
- Build context temporarily needs the SQLMap directory
- The build script automatically cleans up temporary files
- SQLMap data and configuration files are included in the image
