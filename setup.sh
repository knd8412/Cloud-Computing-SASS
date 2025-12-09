#!/bin/bash

################################################################################
# AI Image Analyzer - Linux Setup Script
# Automated installation and deployment script for Ubuntu/Debian systems
#
# This script will:
# 1. Install Docker and Docker Compose
# 2. Generate SSL certificates
# 3. Check for required files (firebase-key.json)
# 4. Build and start all services
# 5. Run health checks
#
# Usage: bash setup.sh
# Or: chmod +x setup.sh && ./setup.sh
################################################################################

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project configuration
PROJECT_NAME="AI Image Analyzer"
REQUIRED_DOCKER_VERSION="20.10"
REQUIRED_COMPOSE_VERSION="2.0"

################################################################################
# Helper Functions
################################################################################

print_header() {
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}  $1${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

check_root() {
    if [ "$EUID" -eq 0 ]; then
        print_error "Please do not run this script as root"
        print_info "Run as regular user. The script will prompt for sudo when needed."
        exit 1
    fi
}

check_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS=$ID
        VERSION=$VERSION_ID
        print_success "Detected OS: $PRETTY_NAME"
    else
        print_error "Cannot detect OS"
        exit 1
    fi

    # Check if Ubuntu/Debian
    if [[ "$OS" != "ubuntu" && "$OS" != "debian" ]]; then
        print_warning "This script is optimized for Ubuntu/Debian"
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
}

################################################################################
# Docker Installation
################################################################################

check_docker() {
    if command -v docker &> /dev/null; then
        DOCKER_VERSION=$(docker --version | grep -oP '\d+\.\d+' | head -1)
        print_success "Docker is installed (version $DOCKER_VERSION)"
        return 0
    else
        return 1
    fi
}

install_docker() {
    print_header "Installing Docker"
    
    print_info "Updating package index..."
    sudo apt-get update -qq
    
    print_info "Installing prerequisites..."
    sudo apt-get install -y -qq \
        apt-transport-https \
        ca-certificates \
        curl \
        gnupg \
        lsb-release \
        software-properties-common

    print_info "Adding Docker's official GPG key..."
    sudo mkdir -p /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/$OS/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

    print_info "Setting up Docker repository..."
    echo \
        "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/$OS \
        $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

    print_info "Installing Docker Engine..."
    sudo apt-get update -qq
    sudo apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

    print_info "Adding current user to docker group..."
    sudo usermod -aG docker $USER

    print_success "Docker installed successfully"
    print_warning "You may need to log out and back in for group changes to take effect"
    
    # Start Docker service
    sudo systemctl start docker
    sudo systemctl enable docker
}

check_docker_compose() {
    if docker compose version &> /dev/null; then
        COMPOSE_VERSION=$(docker compose version | grep -oP '\d+\.\d+' | head -1)
        print_success "Docker Compose is installed (version $COMPOSE_VERSION)"
        return 0
    else
        return 1
    fi
}

################################################################################
# System Requirements Check
################################################################################

check_system_requirements() {
    print_header "Checking System Requirements"
    
    # Check RAM
    TOTAL_RAM=$(free -g | awk '/^Mem:/{print $2}')
    if [ "$TOTAL_RAM" -lt 8 ]; then
        print_warning "System has ${TOTAL_RAM}GB RAM. Recommended: 8GB+ for LLM service"
        print_info "LLM service may fail or run very slowly"
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    else
        print_success "RAM: ${TOTAL_RAM}GB (sufficient)"
    fi
    
    # Check disk space
    AVAILABLE_SPACE=$(df -BG . | awk 'NR==2 {print $4}' | sed 's/G//')
    if [ "$AVAILABLE_SPACE" -lt 10 ]; then
        print_error "Insufficient disk space: ${AVAILABLE_SPACE}GB available"
        print_info "Required: 10GB+ (LLM model is ~3GB)"
        exit 1
    else
        print_success "Disk space: ${AVAILABLE_SPACE}GB available"
    fi
    
    # Check CPU cores
    CPU_CORES=$(nproc)
    if [ "$CPU_CORES" -lt 4 ]; then
        print_warning "System has ${CPU_CORES} CPU cores. Recommended: 4+"
    else
        print_success "CPU cores: ${CPU_CORES}"
    fi
}

################################################################################
# Prerequisites Installation
################################################################################

install_prerequisites() {
    print_header "Installing Prerequisites"
    
    print_info "Installing required packages..."
    sudo apt-get install -y -qq \
        curl \
        wget \
        git \
        openssl \
        python3 \
        python3-pip \
        jq
    
    print_success "Prerequisites installed"
}

################################################################################
# Project Setup
################################################################################

check_required_files() {
    print_header "Checking Required Files"
    
    local all_present=true
    
    # Check firebase-key.json
    if [ -f "firebase-key.json" ]; then
        print_success "firebase-key.json found"
    else
        print_error "firebase-key.json NOT FOUND"
        print_info "This file is required for Firebase authentication"
        print_info "Obtain it from: Firebase Console → Project Settings → Service Accounts"
        print_info "Place it in the project root directory"
        all_present=false
    fi
    
    # Check prometheus.yml
    if [ -f "prometheus.yml" ]; then
        print_success "prometheus.yml found"
    else
        print_warning "prometheus.yml NOT FOUND"
        print_info "Creating default prometheus.yml..."
        create_prometheus_config
    fi
    
    # Check docker-compose.yml
    if [ -f "docker-compose.yml" ]; then
        print_success "docker-compose.yml found"
    else
        print_error "docker-compose.yml NOT FOUND"
        print_info "This file should be in the project root"
        all_present=false
    fi
    
    # Check Dockerfiles
    if [ -f "infra/Dockerfile.vision" ]; then
        print_success "Dockerfile.vision found"
    else
        print_error "infra/Dockerfile.vision NOT FOUND"
        all_present=false
    fi
    
    if [ -f "infra/Dockerfile.llm" ]; then
        print_success "Dockerfile.llm found"
    else
        print_error "infra/Dockerfile.llm NOT FOUND"
        all_present=false
    fi
    
    # YOLO model (will auto-download, but check)
    if [ -f "services/vision-service/app/yolo11n.pt" ]; then
        print_success "yolo11n.pt found (will use existing)"
    else
        print_info "yolo11n.pt will be downloaded during Docker build"
    fi
    
    if [ "$all_present" = false ]; then
        print_error "Some required files are missing"
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
}

create_prometheus_config() {
    cat > prometheus.yml << 'EOF'
global:
  scrape_interval: 15s  # Scrape metrics every 15 seconds

scrape_configs:
  # Vision Service metrics
  - job_name: 'vision-service'
    static_configs:
      - targets: ['vision-service:8002']

  # LLM Service metrics
  - job_name: 'llm-service'
    static_configs:
      - targets: ['llm-service:8003']

  # RabbitMQ metrics (via exporter)
  - job_name: 'rabbitmq'
    static_configs:
      - targets: ['rabbitmq-exporter:9419']
EOF
    print_success "Created default prometheus.yml"
}

################################################################################
# SSL Certificate Generation
################################################################################

generate_ssl_certificates() {
    print_header "Generating SSL Certificates"
    
    # Check if certificates already exist
    if [ -f "services/vision-service/cert.pem" ] && [ -f "services/vision-service/key.pem" ] && \
       [ -f "services/llm-service/cert.pem" ] && [ -f "services/llm-service/key.pem" ]; then
        print_warning "SSL certificates already exist"
        read -p "Regenerate certificates? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            print_info "Using existing certificates"
            return 0
        fi
    fi
    
    print_info "Generating certificates for Vision Service..."
    openssl req -x509 -newkey rsa:4096 -nodes \
        -out services/vision-service/cert.pem \
        -keyout services/vision-service/key.pem \
        -days 365 \
        -subj "/C=GB/ST=London/L=London/O=KCL/OU=CCA/CN=vision-service" \
        2>/dev/null
    
    print_info "Generating certificates for LLM Service..."
    openssl req -x509 -newkey rsa:4096 -nodes \
        -out services/llm-service/cert.pem \
        -keyout services/llm-service/key.pem \
        -days 365 \
        -subj "/C=GB/ST=London/L=London/O=KCL/OU=CCA/CN=llm-service" \
        2>/dev/null
    
    # Set proper permissions
    chmod 644 services/vision-service/cert.pem
    chmod 600 services/vision-service/key.pem
    chmod 644 services/llm-service/cert.pem
    chmod 600 services/llm-service/key.pem
    
    print_success "SSL certificates generated successfully"
    print_info "Certificates valid for 365 days"
    print_info "Location: services/{vision,llm}-service/{cert,key}.pem"
}

################################################################################
# Docker Build and Start
################################################################################

build_services() {
    print_header "Building Docker Services"
    
    print_info "This may take 15-20 minutes (LLM model download + build)..."
    print_info "Building services..."
    
    if docker compose build --progress=plain 2>&1 | tee build.log; then
        print_success "Services built successfully"
    else
        print_error "Build failed. Check build.log for details"
        exit 1
    fi
}

start_services() {
    print_header "Starting Services"
    
    print_info "Starting all services..."
    docker compose up -d
    
    print_success "Services started"
    print_info "Waiting for services to initialize (120 seconds)..."
    
    # Progress bar
    for i in {1..120}; do
        echo -ne "\rProgress: ["
        for ((j=0; j<i/3; j++)); do echo -ne "="; done
        for ((j=i/3; j<40; j++)); do echo -ne " "; done
        echo -ne "] ${i}s/120s"
        sleep 1
    done
    echo ""
    
    print_success "Initialization complete"
}

################################################################################
# Health Checks
################################################################################

check_service_health() {
    print_header "Running Health Checks"
    
    local all_healthy=true
    
    # Check container status
    print_info "Checking container status..."
    if docker compose ps | grep -q "Up"; then
        print_success "Containers are running"
    else
        print_error "Some containers are not running"
        docker compose ps
        all_healthy=false
    fi
    
    echo ""
    
    # Check Vision Service
    print_info "Testing Vision Service (HTTPS)..."
    if curl -k -s -f https://localhost:8000/health > /dev/null 2>&1; then
        print_success "Vision Service is healthy"
    else
        print_error "Vision Service health check failed"
        all_healthy=false
    fi
    
    # Check LLM Service
    print_info "Testing LLM Service (HTTPS)..."
    if curl -k -s -f https://localhost:8001/health > /dev/null 2>&1; then
        print_success "LLM Service is healthy"
    else
        print_error "LLM Service health check failed"
        print_warning "LLM service may still be initializing BitNet model"
        all_healthy=false
    fi
    
    # Check Prometheus
    print_info "Testing Prometheus..."
    if curl -s -f http://localhost:9090/-/healthy > /dev/null 2>&1; then
        print_success "Prometheus is healthy"
    else
        print_error "Prometheus health check failed"
        all_healthy=false
    fi
    
    # Check Grafana
    print_info "Testing Grafana..."
    if curl -s -f http://localhost:3000/api/health > /dev/null 2>&1; then
        print_success "Grafana is healthy"
    else
        print_error "Grafana health check failed"
        all_healthy=false
    fi
    
    # Check RabbitMQ
    print_info "Testing RabbitMQ..."
    if curl -s -f -u admin:admin123 http://localhost:15672/api/health/checks/alarms > /dev/null 2>&1; then
        print_success "RabbitMQ is healthy"
    else
        print_error "RabbitMQ health check failed"
        all_healthy=false
    fi
    
    echo ""
    
    if [ "$all_healthy" = true ]; then
        print_success "All services are healthy!"
    else
        print_warning "Some services failed health checks"
        print_info "Check logs: docker compose logs <service-name>"
    fi
}

################################################################################
# Display Access Information
################################################################################

display_access_info() {
    print_header "Access Information"
    
    echo -e "${GREEN}"
    echo "╔════════════════════════════════════════════════════════════════╗"
    echo "║                    🎉 Setup Complete! 🎉                      ║"
    echo "╚════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
    
    echo ""
    echo -e "${BLUE}📡 Service Endpoints:${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo -e "${GREEN}Vision Service API:${NC}      https://localhost:8000"
    echo -e "${GREEN}Vision Service Docs:${NC}     https://localhost:8000/docs"
    echo -e "${GREEN}LLM Service API:${NC}         https://localhost:8001"
    echo -e "${GREEN}LLM Service Docs:${NC}        https://localhost:8001/docs"
    echo -e "${GREEN}Prometheus:${NC}              http://localhost:9090"
    echo -e "${GREEN}Grafana:${NC}                 http://localhost:3000"
    echo -e "${GREEN}RabbitMQ Management:${NC}     http://localhost:15672"
    echo ""
    
    echo -e "${BLUE}🔑 Credentials:${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo -e "${GREEN}Vision API Key:${NC}          dev-vision-key-12345"
    echo -e "${GREEN}LLM API Key:${NC}             dev-llm-key-11111"
    echo -e "${GREEN}Grafana:${NC}                 admin / admin"
    echo -e "${GREEN}RabbitMQ:${NC}                admin / admin123"
    echo ""
    
    echo -e "${BLUE}🧪 Quick Tests:${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo -e "${YELLOW}# Test Vision Service:${NC}"
    echo "curl -k https://localhost:8000/health"
    echo ""
    echo -e "${YELLOW}# Test with API key:${NC}"
    echo "curl -k https://localhost:8000/api/v1/secure/history \\"
    echo "  -H \"X-API-Key: dev-vision-key-12345\""
    echo ""
    echo -e "${YELLOW}# Upload an image:${NC}"
    echo "curl -k -X POST https://localhost:8000/api/v1/secure/predict \\"
    echo "  -H \"X-API-Key: dev-vision-key-12345\" \\"
    echo "  -F \"file=@test_images/bus.jpg\""
    echo ""
    
    echo -e "${BLUE}📊 Useful Commands:${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo -e "${YELLOW}docker compose ps${NC}              # Check service status"
    echo -e "${YELLOW}docker compose logs -f${NC}         # View all logs"
    echo -e "${YELLOW}docker compose down${NC}            # Stop all services"
    echo -e "${YELLOW}docker compose restart${NC}         # Restart services"
    echo ""
    
    echo -e "${YELLOW}⚠️  Note:${NC} HTTPS uses self-signed certificates."
    echo "    Use ${GREEN}-k${NC} flag with curl or accept browser warnings."
    echo ""
}

################################################################################
# Main Setup Flow
################################################################################

main() {
    clear
    
    echo -e "${BLUE}"
    cat << "EOF"
    ╔═══════════════════════════════════════════════════════════════╗
    ║                                                               ║
    ║             AI Image Analyzer - Setup Script                 ║
    ║                                                               ║
    ║       Automated installation for Linux (Ubuntu/Debian)       ║
    ║                                                               ║
    ╚═══════════════════════════════════════════════════════════════╝
EOF
    echo -e "${NC}"
    
    # Preliminary checks
    check_root
    check_os
    
    # System requirements
    check_system_requirements
    
    # Install prerequisites
    install_prerequisites
    
    # Docker installation
    if ! check_docker; then
        print_warning "Docker not found"
        read -p "Install Docker? (Y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]] || [[ -z $REPLY ]]; then
            install_docker
        else
            print_error "Docker is required. Exiting."
            exit 1
        fi
    fi
    
    if ! check_docker_compose; then
        print_error "Docker Compose not found"
        print_info "Docker Compose should be installed with Docker"
        exit 1
    fi
    
    # Project setup
    check_required_files
    
    # Generate SSL certificates
    generate_ssl_certificates
    
    # Build and start
    read -p "$(echo -e ${BLUE}Start building services? This will take 15-20 minutes. [Y/n]: ${NC})" -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]] || [[ -z $REPLY ]]; then
        build_services
        start_services
        
        # Health checks
        check_service_health
        
        # Display info
        display_access_info
    else
        print_info "Skipping build. You can build later with: docker compose build"
    fi
    
    echo ""
    print_success "Setup script completed!"
    echo ""
}

# Run main function
main "$@"