# Cloud Computing Coursework
All main endpoints require a Firebase ID token sent as Authorization: Bearer <idToken>.
You can create users using /auth/register and obtain tokens using Firebase client SDK or REST API.



# Preview of the output of **cost_calculator.py**:

STAGE 8: Infrastructure Cost Estimation


--- SCENARIO 1: Current Requirements ---
Vision Service: 100 users
LLM Service: 100 users
RabbitMQ Service: 100,000 users

============================================================
INFRASTRUCTURE COST BREAKDOWN
============================================================

1. COMPUTE (EC2)
   Vision Service: 1 instances
   LLM Service: 1 instances
   RabbitMQ Service: 1 instances
   Total Compute Cost: $364.42/month

2. LOAD BALANCER (ALB)
   Cost: $74.83/month

3. FIREBASE (F constant)
   Authentication: $0.00/month
   Firestore Storage: $18.00/month
   Firestore Reads: $6.00/month
   Firestore Writes: $9.00/month
   Cloud Storage: $13.00/month
   Bandwidth: $120.00/month
   Total Firebase (F): $166.00/month

4. NETWORK (Data Transfer)
   Cost: $180.00/month

5. STORAGE (EBS)
   Cost: $16.00/month

============================================================
TOTAL MONTHLY COST: $801.24
TOTAL ANNUAL COST: $9614.89
============================================================


--- SCENARIO 2: Scaled to 200,000 Users ---
Vision Service: 200 users
LLM Service: 200 users
RabbitMQ Service: 200,000 users

============================================================
INFRASTRUCTURE COST BREAKDOWN
============================================================

1. COMPUTE (EC2)
   Vision Service: 2 instances
   LLM Service: 2 instances
   RabbitMQ Service: 1 instances
   Total Compute Cost: $607.36/month

2. LOAD BALANCER (ALB)
   Cost: $74.83/month

3. FIREBASE (F constant)
   Authentication: $0.00/month
   Firestore Storage: $18.00/month
   Firestore Reads: $6.00/month
   Firestore Writes: $9.00/month
   Cloud Storage: $13.00/month
   Bandwidth: $120.00/month
   Total Firebase (F): $166.00/month

4. NETWORK (Data Transfer)
   Cost: $180.00/month

5. STORAGE (EBS)
   Cost: $16.00/month

============================================================
TOTAL MONTHLY COST: $1044.18
TOTAL ANNUAL COST: $12530.22
============================================================


============================================================
COST FORMULAS
============================================================

Total_Monthly_Cost = C_compute + C_loadbalancer + F + C_network + C_storage

Where:
    C_compute = (N_vision + N_llm + N_rabbitmq) × P_instance

    N_vision = ⌈Users_vision / 100⌉
    N_llm = ⌈Users_llm / 100⌉
    N_rabbitmq = ⌈(Users_rabbitmq × 10) / (3600 × 5000)⌉

    P_instance = $121.47 (EC2 t3.xlarge monthly)
    C_loadbalancer = $74.83
    F = Firebase costs (authentication + storage + operations)
    C_network = Bandwidth_GB × $0.09
    C_storage = Storage_GB × $0.08

Cost per user ≈ Total_Cost / Total_Users










## SSL Certificate Generation

### Windows:
```cmd
generate_ssl_certs.bat
```

### Linux/Mac:
```bash
bash generate_ssl_certs.sh
# or make it executable first:
chmod +x generate_ssl_certs.sh
./generate_ssl_certs.sh
```

### Alternative (Docker - works on both):
```cmd
generate_ssl_certs_docker.bat   # Windows
```
```bash
bash generate_ssl_certs_docker.sh   # Linux
```