# Stage 8: Infrastructure Cost Estimation

## System Architecture Overview

Our SaaS system consists of:
1. **Vision Service (YOLO11n)**: Object detection service
2. **LLM Service (BitNet)**: Natural language processing service  
3. **RabbitMQ Service**: Message queue for post-processing (connects both services)
4. **Firebase**: Authentication and storage (Firestore + Storage)

## Cost Assumptions:

### Usage Patterns
- **YOLO Service**: 100 concurrent users
- **LLM Service**: 100 concurrent users
- **RabbitMQ Service**: 100,000 concurrent users
- **Average requests per user**: 10 requests/hour
- **Operating hours**: 24/7 (730 hours/month)

### Resource Specifications
Per coursework constraints: **4 vCPUs, 16GB RAM maximum per service**

---

## 1. Compute Costs (AWS EC2)

### Instance Selection: AWS EC2 t3.xlarge
- **Specifications**: 4 vCPUs, 16GB RAM
- **Price**: $0.1664/hour (US East ohio, on-demand)
- **Monthly cost**: $0.1664 × 24 × (365 ÷ 12) = **$121.47/month**

### Service Requirements

#### A. Vision Service (YOLO - 100 users)
- **Instances needed**: 1 instance (100 users with inference workload)
- **Monthly cost**: 1 × $121.47 = **$121.47**

#### B. LLM Service (BitNet - 100 users)  
- **Instances needed**: 1 instance (100 users, lightweight BitNet model)
- **Monthly cost**: 1 × $121.47 = **$121.47**

#### C. RabbitMQ Service (100,000 users)
Assuming each user generates 10 messages/hour:
- **Total messages**: 100,000 users × 10 = 1,000,000 messages/hour
- **Messages per second**: 1,000,000 ÷ 3,600 ≈ 278 msgs/sec

RabbitMQ throughput on t3.xlarge: ~10,000-50,000 msgs/sec (depending on message size)
- **Instances needed**: 1 instance (sufficient for 278 msgs/sec)
- **Monthly cost**: 1 × $121.47 = **$121.47**

**Total Compute Cost ( A + B + C )**: $121.47 + $121.47 + $121.47 = **$364.41/month**

---

## 2. Load Balancing (AWS Application Load Balancer)

Required for distributing traffic across services:
- **ALB cost**: $0.0225/hour = $16.43/month
- **LCU cost** (Load Balancer Capacity Units): ~$0.008/LCU-hour
- Estimated 10 LCUs: $0.008 × 10 × 730 = $58.40/month

**Total Load Balancer Cost**: $16.43 + $58.40 = **$74.83/month**

---

## 3. Firebase Costs (Constant F)

### A. Firebase Authentication
- **Free tier**: 50,000 MAU (Monthly Active Users)
- **Cost for 100,200 users**: First 50K free, then $0.0055/user
  - (100,200 - 50,000) × $0.0055 = **$276.10/month**

### B. Cloud Firestore (Database)
Assuming storage of request logs and results:
- **Stored data**: 100GB
- **Storage cost**: 100GB × $0.18/GB = **$18/month**
- **Document reads**: 10M reads/month × $0.06/100K = **$6/month**
- **Document writes**: 5M writes/month × $0.18/100K = **$9/month**

### C. Firebase Cloud Storage
For storing model outputs (images, processed data):
- **Storage**: 500GB × $0.026/GB = **$13/month**
- **Download bandwidth**: 1TB × $0.12/GB = **$122.88/month**

**Firebase Total (F)**: $276.10 + $18 + $6 + $9 + $13 + $122.88 = **$444.98/month**

---

## 4. Networking Costs (AWS Data Transfer)

- **Inbound data transfer**: Free
- **Outbound data transfer**: 
  - First 10TB: $0.09/GB
  - Estimated 2TB/month: 2,000GB × $0.09 = **$180/month**

---

## 5. Storage Costs (AWS EBS)

For application data and logs:
- **General Purpose SSD (gp3)**: $0.08/GB-month
- **Total storage**: 200GB × $0.08 = **$16/month**

---

## Cost Formulas

### Monthly Cost Formula

```
Total_Monthly_Cost = C_compute + C_loadbalancer + F + C_network + C_storage

Where:
- C_compute = N_vision × P_instance + N_llm × P_instance + N_rabbitmq × P_instance
- N_vision = ⌈Users_vision / Capacity_per_instance⌉
- N_llm = ⌈Users_llm / Capacity_per_instance⌉  
- N_rabbitmq = ⌈(Users_rabbitmq × Msgs_per_user × Processing_time) / Instance_capacity⌉
- P_instance = $121.47 (t3.xlarge monthly cost)
- C_loadbalancer = $74.83
- F = $444.98 (Firebase constant)
- C_network = Bandwidth_GB × $0.09
- C_storage = Storage_GB × $0.08
```

### Scaling Formula for 200,000 Users

```
Total_Cost_200K = C_compute_scaled + C_loadbalancer + F_scaled + C_network_scaled + C_storage

Where:
- Vision Service: 200 users → 2 instances = 2 × $121.47 = $242.94
- LLM Service: 200 users → 2 instances = 2 × $121.47 = $242.94
- RabbitMQ: 200,000 users → 556 msgs/sec → 2 instances = 2 × $121.47 = $242.94
- F_scaled = Firebase for ~200K users ≈ $1,100/month
- C_network_scaled ≈ $360/month (doubled traffic)
```

**Total for 200,000 concurrent users**: $242.94 + $242.94 + $242.94 + $74.83 + $1,100 + $360 + $16 = **$2,279.65/month**

---

## Monthly Cost Summary (Current Scale)

| Component | Cost (USD) |
|-----------|------------|
| Vision Service (EC2) | $121.47 |
| LLM Service (EC2) | $121.47 |
| RabbitMQ Service (EC2) | $121.47 |
| Load Balancer (ALB) | $74.83 |
| Firebase (F) | $444.98 |
| Data Transfer | $180.00 |
| Storage (EBS) | $16.00 |
| **TOTAL** | **$1,080.22/month** |

---

## Annual Cost Projection

**Monthly**: $1,080.22  
**Annual**: $12,962.64  
---

## Scalability Considerations

### Linear Scaling Model
- **100 users**: $1,080.22/month
- **200,000 users**: $2,279.65/month
- **Cost per user**: ~$0.011-$0.014/month

### Bottleneck Analysis
- **RabbitMQ**: Current setup handles 100K users; may need clustering beyond 150K
- **Firebase**: Costs scale linearly with users
- **Compute**: Near-linear scaling until reaching multi-instance orchestration overhead