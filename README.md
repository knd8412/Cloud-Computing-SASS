https://github.com/5CCSACCA/coursework-knd8412

# AI Image Analyzer

Cloud-based microservices system that uses YOLO for object detection and BitNet LLM for generating captions. Built as part of King's College London Cloud Computing coursework.

## What It Does

Upload an image → Vision service detects objects → Sends to LLM service via RabbitMQ → Gets a generated caption. Everything runs in Docker with HTTPS security and monitoring.

## Tech Stack

- **Vision Service**: YOLO11n object detection (Python/FastAPI)
- **LLM Service**: BitNet 1.58-bit LLM (2B parameters)
- **Messaging**: RabbitMQ for async communication
- **Auth**: Firebase Authentication + API Keys
- **Storage**: SQLite + Firestore
- **Monitoring**: Prometheus + Grafana
- **Security**: HTTPS (self-signed certs), API key auth

## Quick Start

### Requirements

You need these files (not in repo for security):
- `firebase-key.json` - Get from Firebase Console → Project Settings → Service Accounts
- Docker Desktop (Windows) or Docker Engine (Linux)
- 8GB+ RAM, 10GB disk space

### Setup

**Linux:**
```bash
chmod +x setup.sh
./setup.sh
```

**Windows:**
```cmd
setup.bat
```

The script installs Docker (Linux only), generates SSL certs, builds everything, and starts the services. Takes about 20 minutes on first run (LLM model is 3GB).

### Manual Setup

If the script doesn't work:

```bash
# 1. Generate SSL certificates
bash generate_ssl_certs.sh  # or .bat on Windows

# 2. Build and start
docker compose build
docker compose up -d

# 3. Wait for startup (especially LLM service)
sleep 120

# 4. Test it
curl -k https://localhost:8000/health
```

## Stage-by-Stage Build

### Stage 1-2: Basic Services
Set up Vision (YOLO) and LLM (BitNet) services with FastAPI. Each has SQLite for local storage.

### Stage 3: RabbitMQ Integration
Vision service publishes detection results to a queue, LLM service consumes them and generates captions. Async pipeline works end-to-end.

### Stage 4-5: Firebase
Added Firebase Authentication for user login and Firestore for cloud storage. All endpoints now require Firebase ID tokens.

### Stage 6-7: Monitoring
Prometheus scrapes metrics from both services. Grafana visualizes request rates, inference times, queue depths, etc.

### Stage 8: Cost Analysis
Calculated AWS deployment costs. Main insight: C_total = C_compute + C_loadbalancer + F (Firebase) + C_network + C_storage. Around $800/month for 100 users, scales to $1000+ for 200 users.

### Stage 9: Enhanced Metrics
Added RabbitMQ exporter, custom application metrics, and comprehensive service health monitoring.

### Stage 10: Testing
Built pytest suite with 16 passing tests and 44% code coverage. Includes mocked Firebase, Prometheus cleanup, and BitNet inference tests.

### Stage 11: Security (Current)
- **HTTPS encryption**: Self-signed certs for both services
- **API Key auth**: Service-level authentication (X-API-Key header)
- **Dual auth**: Protected endpoints need both API key AND Firebase token
- **Route separation**: Public (health), protected (with API key), secure (API key + Firebase)
- **Network isolation**: Docker network, only necessary ports exposed

## API Usage

### Public Endpoints (No auth)
```bash
curl -k https://localhost:8000/health
curl -k https://localhost:8001/health
```

### Protected Endpoints (API key required)
```bash
# Get history
curl -k https://localhost:8000/api/v1/secure/history \
  -H "X-API-Key: dev-vision-key-12345"

# Upload image
curl -k -X POST https://localhost:8000/api/v1/secure/predict \
  -H "X-API-Key: dev-vision-key-12345" \
  -F "file=@test_images/bus.jpg"
```

### Secure Endpoints (API key + Firebase token)
```bash
# Generate text
curl -k -X POST https://localhost:8001/api/v1/secure/generate \
  -H "X-API-Key: dev-llm-key-11111" \
  -H "Authorization: Bearer <FIREBASE_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello", "max_tokens": 50}'
```

## API Keys

- Vision: `dev-vision-key-12345`
- LLM: `dev-llm-key-11111`
- Grafana: admin/admin
- RabbitMQ: admin/admin123

## Swagger UI

Access at https://localhost:8000/docs and https://localhost:8001/docs

Click the **Authorize** button, enter your API key, then test endpoints interactively. Your browser will warn about the self-signed certificate - just click through it.

## Monitoring

- **Prometheus**: http://localhost:9090 - Query metrics, check targets
- **Grafana**: http://localhost:3000 - Visualize dashboards (login: admin/admin)
- **RabbitMQ**: http://localhost:15672 - Check queues (login: admin/admin123)

## Testing

Run the test suite:
```bash
pip install -r requirements-test.txt
python run_tests.py
```

Results: 16 tests pass (73%), 44% code coverage. Tests mock Firebase and Prometheus to avoid external dependencies.

## Troubleshooting

**Services won't start**: Check logs with `docker logs vision-service` or `docker logs llm-service`

**LLM takes forever to build**: Normal. It downloads 3GB model and compiles C++ code. First build takes 15-20 minutes.

**Port conflicts**: Change ports in docker-compose.yml or stop whatever's using 8000/8001

**Out of memory**: Increase Docker Desktop memory to 8GB+ in Settings → Resources

**RabbitMQ auth errors**: Make sure `messaging.py` files use `amqp://admin:admin123@rabbitmq:5672/`

**SSL errors**: Regenerate certs with `generate_ssl_certs.sh` (Linux) or `.bat` (Windows)

## Project Structure

```
coursework-knd8412/
├── services/
│   ├── vision-service/app/    # YOLO detection API
│   └── llm-service/app/        # BitNet caption API
├── infra/                      # Dockerfiles
├── tests/                      # Pytest suite
├── docker-compose.yml          # Orchestration
├── prometheus.yml              # Metrics config
├── firebase-key.json           # Secret (not in repo)
├── setup.sh / setup.bat        # Automated setup
└── README.md                   # This file
```

## What's Not Included

These files must be obtained separately:

1. **firebase-key.json** - Get from Firebase Console (never commit this!)
2. **yolo11n.pt** - Auto-downloads during build or get from Ultralytics releases
3. **SSL certificates** - Generated by setup script or `generate_ssl_certs.sh`

All are excluded from Git for security.

## Security Notes

This uses self-signed certificates for development. For production:
- Use Let's Encrypt or AWS Certificate Manager for real certs
- Store API keys in environment variables or secrets manager
- Enable CORS properly
- Add rate limiting
- Use stronger passwords for RabbitMQ/Grafana

Firebase credentials are stored separately and mounted as read-only volumes. Never commit `firebase-key.json` to version control.

## System Requirements

**Minimum**: 8GB RAM, 10GB disk, 2 CPU cores (will be slow)  
**Recommended**: 16GB RAM, 20GB disk, 4+ CPU cores

Docker needs most of the RAM for the LLM service.

## Useful Commands

```bash
docker compose ps              # Check status
docker compose logs -f         # View logs
docker compose restart         # Restart everything
docker compose down            # Stop everything
docker compose down -v         # Stop and delete volumes
```

## Development Notes

This project uses AI-assisted development tools. All generated code has been reviewed, tested, and integrated by me. The architecture and design decisions are my own work.

## Cost Analysis Summary

AWS deployment costs (from Stage 8):
- 100 users: ~$800/month ($9,600/year)
- 200 users: ~$1,000/month ($12,500/year)

Main costs: EC2 instances (compute), Firebase (F constant), network bandwidth. RabbitMQ scales well - one instance handles 200K users.

## Author

Kamyar Nadarkhanidinehkaboudi
Cloud Computing (CCA)  
King's College London  
2025-2026

## Acknowledgments

- Ultralytics for YOLO11
- Microsoft for BitNet
- Firebase for backend services
- Docker for containerization

## License

Educational project for KCL coursework.