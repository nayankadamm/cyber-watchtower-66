#!/bin/bash
# Build script for SQLMap Scanner Docker Image
# This script copies the SQLMap tool and builds the Docker image

set -e  # Exit on error

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SQLMAP_SOURCE="/home/nayan/wipro_project/sqlmap-master"
SQLMAP_DEST="${SCRIPT_DIR}/sqlmap-master"

echo "=========================================="
echo "SQLMap Scanner Docker Build Script"
echo "=========================================="
echo ""

# Check if SQLMap source exists
if [ ! -d "$SQLMAP_SOURCE" ]; then
    echo "❌ Error: SQLMap source not found at: $SQLMAP_SOURCE"
    echo "Please ensure SQLMap is installed at this location."
    exit 1
fi

echo "✓ Found SQLMap at: $SQLMAP_SOURCE"

# Check if sqlmap.py exists
if [ ! -f "$SQLMAP_SOURCE/sqlmap.py" ]; then
    echo "❌ Error: sqlmap.py not found in $SQLMAP_SOURCE"
    exit 1
fi

echo "✓ Verified sqlmap.py exists"
echo ""

# Clean up any previous copy
if [ -d "$SQLMAP_DEST" ]; then
    echo "🧹 Cleaning up previous SQLMap copy..."
    rm -rf "$SQLMAP_DEST"
fi

# Copy SQLMap to build context
echo "📦 Copying SQLMap to build context..."
cp -r "$SQLMAP_SOURCE" "$SQLMAP_DEST"
echo "✓ SQLMap copied successfully"
echo ""

# Build Docker image
echo "🐳 Building Docker image..."
docker build -t sqlmap-scanner:latest "$SCRIPT_DIR"

BUILD_STATUS=$?

# Clean up the copied directory
echo ""
echo "🧹 Cleaning up build context..."
rm -rf "$SQLMAP_DEST"
echo "✓ Cleanup complete"
echo ""

if [ $BUILD_STATUS -eq 0 ]; then
    echo "=========================================="
    echo "✅ Build completed successfully!"
    echo "=========================================="
    echo ""
    echo "Image: sqlmap-scanner:latest"
    echo ""
    echo "Test the image with:"
    echo "  docker run sqlmap-scanner:latest --help"
    echo ""
    echo "Run a scan with:"
    echo "  docker run -v \$(pwd)/output:/output sqlmap-scanner:latest \"http://example.com?id=1\" \"scan_id\""
    echo ""
else
    echo "=========================================="
    echo "❌ Build failed!"
    echo "=========================================="
    exit 1
fi
