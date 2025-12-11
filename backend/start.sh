#!/bin/bash

###############################################################################
# Cyber Watchtower Backend - Auto Setup Script
# Automatically detects and uses Docker or Podman
###############################################################################

# Colors for output
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}"
cat << "EOF"
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║     ____      _                _      __    __           ║
║    / ___\_  _| |__   ___ _ __ | |    / / /\ \ \__ _ _ __ ║
║   / /  / / | | '_ \ / _ \ '__|| |    \ \/  \/ / _` | '__|║
║  / /_ | |_| | |_) |  __/ |   | |     \  /\  / (_| | |   ║
║  \___| \__, |_.__/ \___|_|   |_|      \/  \/ \__,_|_|   ║
║        |___/                                              ║
║                Watchtower Backend Setup                   ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
EOF
echo -e "${NC}"

echo ""
echo -e "${BLUE}🔍 Detecting container runtime...${NC}"
echo ""

# Check what's available
HAS_DOCKER=false
HAS_PODMAN=false

if command -v docker &> /dev/null && docker ps &> /dev/null 2>&1; then
    HAS_DOCKER=true
    DOCKER_VERSION=$(docker --version)
fi

if command -v podman &> /dev/null; then
    HAS_PODMAN=true
    PODMAN_VERSION=$(podman --version)
fi

# Display what's available
if [ "$HAS_DOCKER" = true ]; then
    echo -e "${GREEN}✅ Docker found: $DOCKER_VERSION${NC}"
fi

if [ "$HAS_PODMAN" = true ]; then
    echo -e "${GREEN}✅ Podman found: $PODMAN_VERSION${NC}"
fi

echo ""

# Decide which to use
if [ "$HAS_DOCKER" = false ] && [ "$HAS_PODMAN" = false ]; then
    echo -e "${YELLOW}❌ Neither Docker nor Podman is installed!${NC}"
    echo ""
    echo "Please install one of the following:"
    echo ""
    echo "🐳 Docker:"
    echo "   Ubuntu/Debian: curl -fsSL https://get.docker.com | sh"
    echo "   Mac/Windows:   https://www.docker.com/products/docker-desktop"
    echo ""
    echo "🐧 Podman (Linux only):"
    echo "   Ubuntu/Debian: sudo apt-get install podman"
    echo "   Fedora:        sudo dnf install podman"
    echo ""
    exit 1
fi

# Both available - let user choose
if [ "$HAS_DOCKER" = true ] && [ "$HAS_PODMAN" = true ]; then
    echo "Both Docker and Podman are available!"
    echo ""
    echo "Which one would you like to use?"
    echo "  1) Docker (recommended for Mac/Windows)"
    echo "  2) Podman (recommended for Linux)"
    echo ""
    read -p "Enter choice (1 or 2): " choice
    
    case $choice in
        1)
            echo ""
            echo -e "${GREEN}🐳 Using Docker${NC}"
            ./setup.sh
            ;;
        2)
            echo ""
            echo -e "${GREEN}🐧 Using Podman${NC}"
            ./setup-podman.sh
            ;;
        *)
            echo -e "${YELLOW}Invalid choice. Using Docker by default.${NC}"
            ./setup.sh
            ;;
    esac
    
elif [ "$HAS_DOCKER" = true ]; then
    echo -e "${GREEN}🐳 Using Docker${NC}"
    echo ""
    ./setup.sh
    
elif [ "$HAS_PODMAN" = true ]; then
    echo -e "${GREEN}🐧 Using Podman${NC}"
    echo ""
    ./setup-podman.sh
fi
