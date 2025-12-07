"""
Stage 8: Infrastructure Cost Calculator
Calculates AWS infrastructure costs for the SaaS application
"""

import math

class InfrastructureCostCalculator:
    def __init__(self):
        # AWS EC2 t3.xlarge pricing (4 vCPU, 16GB RAM)
        self.ec2_hourly_rate = 0.1664  # USD per hour
        self.hours_per_month = 730
        
        # AWS ALB pricing
        self.alb_hourly_rate = 0.0225
        self.lcu_hourly_rate = 0.008
        
        # AWS data transfer (outbound)
        self.data_transfer_rate = 0.09  # USD per GB
        
        # AWS EBS gp3
        self.ebs_rate = 0.08  # USD per GB-month
        
        # Firebase pricing
        self.firebase_auth_free_tier = 50000
        self.firebase_auth_rate = 0.0055  # per user above free tier
        self.firestore_storage_rate = 0.18  # per GB
        self.firestore_read_rate = 0.06  # per 100K reads
        self.firestore_write_rate = 0.18  # per 100K writes
        self.firebase_storage_rate = 0.026  # per GB
        self.firebase_bandwidth_rate = 0.12  # per GB
        
    def calculate_ec2_monthly_cost(self):
        """Calculate monthly cost for one EC2 t3.xlarge instance"""
        return self.ec2_hourly_rate * self.hours_per_month
    
    def calculate_instances_needed(self, users, capacity_per_instance):
        """Calculate number of instances needed"""
        return math.ceil(users / capacity_per_instance)
    
    def calculate_rabbitmq_instances(self, users, msgs_per_user_per_hour):
        """
        Calculate RabbitMQ instances needed
        Assuming t3.xlarge can handle ~10,000 msgs/sec
        """
        total_msgs_per_hour = users * msgs_per_user_per_hour
        msgs_per_second = total_msgs_per_hour / 3600
        
        # Conservative estimate: 5000 msgs/sec per instance
        instance_capacity = 5000
        instances_needed = math.ceil(msgs_per_second / instance_capacity)
        
        return max(1, instances_needed)  # At least 1 instance
    
    def calculate_firebase_costs(self, total_users, storage_gb, 
                                 monthly_reads, monthly_writes,
                                 cloud_storage_gb, bandwidth_gb):
        """Calculate Firebase costs (F constant)"""
        # Authentication
        auth_users = max(0, total_users - self.firebase_auth_free_tier)
        auth_cost = auth_users * self.firebase_auth_rate
        
        # Firestore
        storage_cost = storage_gb * self.firestore_storage_rate
        read_cost = (monthly_reads / 100000) * self.firestore_read_rate
        write_cost = (monthly_writes / 100000) * self.firestore_write_rate
        
        # Cloud Storage
        cloud_storage_cost = cloud_storage_gb * self.firebase_storage_rate
        bandwidth_cost = bandwidth_gb * self.firebase_bandwidth_rate
        
        total_firebase = (auth_cost + storage_cost + read_cost + 
                         write_cost + cloud_storage_cost + bandwidth_cost)
        
        return {
            'auth': auth_cost,
            'firestore_storage': storage_cost,
            'firestore_reads': read_cost,
            'firestore_writes': write_cost,
            'cloud_storage': cloud_storage_cost,
            'bandwidth': bandwidth_cost,
            'total': total_firebase
        }
    
    def calculate_total_cost(self, vision_users=100, llm_users=100, 
                            rabbitmq_users=100000, 
                            requests_per_user_hour=10):
        """Calculate total monthly infrastructure cost
        
        Note: rabbitmq_users represents message throughput capacity,
        not unique authenticated users. Total unique users = vision_users + llm_users
        """
        
        # EC2 instance cost
        instance_cost = self.calculate_ec2_monthly_cost()
        
        # Service instances
        vision_instances = self.calculate_instances_needed(vision_users, 100)
        llm_instances = self.calculate_instances_needed(llm_users, 100)
        rabbitmq_instances = self.calculate_rabbitmq_instances(
            rabbitmq_users, requests_per_user_hour
        )
        
        # Compute costs
        compute_cost = (vision_instances + llm_instances + rabbitmq_instances) * instance_cost
        
        # Load balancer
        alb_fixed = self.alb_hourly_rate * self.hours_per_month
        alb_lcu = 10 * self.lcu_hourly_rate * self.hours_per_month  # Assuming 10 LCUs
        loadbalancer_cost = alb_fixed + alb_lcu
        
        # Firebase (F constant)
        # Total unique users (not message throughput)
        total_unique_users = vision_users + llm_users
        firebase_costs = self.calculate_firebase_costs(
            total_users=total_unique_users,
            storage_gb=100,  # Firestore storage
            monthly_reads=10000000,  # 10M reads
            monthly_writes=5000000,  # 5M writes
            cloud_storage_gb=500,  # Cloud Storage
            bandwidth_gb=1000  # 1TB bandwidth
        )
        
        # Network costs (data transfer out)
        network_cost = 2000 * self.data_transfer_rate  # 2TB outbound
        
        # Storage costs (EBS)
        storage_cost = 200 * self.ebs_rate  # 200GB
        
        # Total
        total_cost = (compute_cost + loadbalancer_cost + 
                     firebase_costs['total'] + network_cost + storage_cost)
        
        return {
            'compute': {
                'vision_instances': vision_instances,
                'llm_instances': llm_instances,
                'rabbitmq_instances': rabbitmq_instances,
                'cost': compute_cost
            },
            'loadbalancer': loadbalancer_cost,
            'firebase': firebase_costs,
            'network': network_cost,
            'storage': storage_cost,
            'total': total_cost
        }
    
    def print_cost_breakdown(self, costs):
        """Print formatted cost breakdown"""
        print("=" * 60)
        print("INFRASTRUCTURE COST BREAKDOWN")
        print("=" * 60)
        
        print(f"\n1. COMPUTE (EC2)")
        print(f"   Vision Service: {costs['compute']['vision_instances']} instances")
        print(f"   LLM Service: {costs['compute']['llm_instances']} instances")
        print(f"   RabbitMQ Service: {costs['compute']['rabbitmq_instances']} instances")
        print(f"   Total Compute Cost: ${costs['compute']['cost']:.2f}/month")
        
        print(f"\n2. LOAD BALANCER (ALB)")
        print(f"   Cost: ${costs['loadbalancer']:.2f}/month")
        
        print(f"\n3. FIREBASE (F constant)")
        print(f"   Authentication: ${costs['firebase']['auth']:.2f}/month")
        print(f"   Firestore Storage: ${costs['firebase']['firestore_storage']:.2f}/month")
        print(f"   Firestore Reads: ${costs['firebase']['firestore_reads']:.2f}/month")
        print(f"   Firestore Writes: ${costs['firebase']['firestore_writes']:.2f}/month")
        print(f"   Cloud Storage: ${costs['firebase']['cloud_storage']:.2f}/month")
        print(f"   Bandwidth: ${costs['firebase']['bandwidth']:.2f}/month")
        print(f"   Total Firebase (F): ${costs['firebase']['total']:.2f}/month")
        
        print(f"\n4. NETWORK (Data Transfer)")
        print(f"   Cost: ${costs['network']:.2f}/month")
        
        print(f"\n5. STORAGE (EBS)")
        print(f"   Cost: ${costs['storage']:.2f}/month")
        
        print(f"\n{'=' * 60}")
        print(f"TOTAL MONTHLY COST: ${costs['total']:.2f}")
        print(f"TOTAL ANNUAL COST: ${costs['total'] * 12:.2f}")
        print(f"{'=' * 60}\n")


def main():
    calculator = InfrastructureCostCalculator()
    
    print("STAGE 8: Infrastructure Cost Estimation\n")
    
    # Scenario 1: Current requirements
    print("\n--- SCENARIO 1: Current Requirements ---")
    print("Vision Service: 100 users")
    print("LLM Service: 100 users")
    print("RabbitMQ Service: 100,000 users\n")
    
    costs_current = calculator.calculate_total_cost(
        vision_users=100,
        llm_users=100,
        rabbitmq_users=100000
    )
    calculator.print_cost_breakdown(costs_current)
    
    # Scenario 2: Scaled to 200,000 users
    print("\n--- SCENARIO 2: Scaled to 200,000 Users ---")
    print("Vision Service: 200 users")
    print("LLM Service: 200 users")
    print("RabbitMQ Service: 200,000 users\n")
    
    costs_scaled = calculator.calculate_total_cost(
        vision_users=200,
        llm_users=200,
        rabbitmq_users=200000
    )
    calculator.print_cost_breakdown(costs_scaled)
    
    # Cost formulas
    print("\n" + "=" * 60)
    print("COST FORMULAS")
    print("=" * 60)
    print("""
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
    """)


if __name__ == "__main__":
    main()