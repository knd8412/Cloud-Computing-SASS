# Stage 9 – Monitoring and Health Checks

In this stage I added basic monitoring features to both microservices:

- **Health endpoints**
  - `GET /health` on `vision-service` (port 8000)
  - `GET /health` on `llm-service` (port 8001)
  - Used to quickly verify that each service is running inside Docker.

- **Request logging**
  - Each call to the main endpoints now logs a message with request details.
  - Errors are logged with stack traces using the Python `logging` module.

- **Simple metrics**
  - Each service maintains in-memory counters:
    - `total_requests`
    - `total_errors`
  - Exposed via `GET /metrics`, returning a JSON object with the current counts.
  - This simulates basic observability/monitoring similar to Prometheus metrics.

These changes make it easier to debug issues and demonstrate that the system is observable in production-like conditions.
