#!/bin/bash
# generate_ssl_certs.sh - Generate self-signed SSL certificates for Vision Service

echo "Generating SSL certificates for Vision Service..."

# Generate certificate and private key for Vision Service
openssl req -x509 -newkey rsa:4096 -nodes \
    -out services/vision-service/cert.pem \
    -keyout services/vision-service/key.pem \
    -days 365 \
    -subj "/C=GB/ST=London/L=London/O=KCL/OU=CCA/CN=vision-service"

echo "✅ Vision Service SSL certificates generated!"
echo "   - Certificate: services/vision-service/cert.pem"
echo "   - Private Key: services/vision-service/key.pem"

# Also create for LLM service (optional, for future)
openssl req -x509 -newkey rsa:4096 -nodes \
    -out services/llm-service/cert.pem \
    -keyout services/llm-service/key.pem \
    -days 365 \
    -subj "/C=GB/ST=London/L=London/O=KCL/OU=CCA/CN=llm-service"

echo "✅ LLM Service SSL certificates generated!"
echo "   - Certificate: services/llm-service/cert.pem"
echo "   - Private Key: services/llm-service/key.pem"

echo ""
echo "Certificates valid for 365 days"
echo "Note: These are self-signed certificates for development only"