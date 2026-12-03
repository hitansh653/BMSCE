import numpy as np

# =====================================================================
# 1. DATA CENTER CONFIGURATION (INPUTS)
# =====================================================================
# Physical Servers: (CPU Cores, RAM in GB, Idle Power in Watts, Max Power in Watts)
SERVERS = [
    {"name": "Server_0", "cpu": 16, "ram": 64, "p_idle": 120, "p_max": 300},
    {"name": "Server_1", "cpu": 16, "ram": 64, "p_idle": 120, "p_max": 300},
    {"name": "Server_2", "cpu": 16, "ram": 64, "p_idle": 120, "p_max": 300},
    {"name": "Server_3", "cpu": 16, "ram": 64, "p_idle": 120, "p_max": 300},
    {"name": "Server_4", "cpu": 16, "ram": 64, "p_idle": 120, "p_max": 300},
]

# Virtual Machines to place: (CPU Cores, RAM in GB)
VMS = [
    {"id": "VM_0", "cpu": 4, "ram": 16},
    {"id": "VM_1", "cpu": 6, "ram": 24},
    {"id": "VM_2", "cpu": 2, "ram": 8},
    {"id": "VM_3", "cpu": 8, "ram": 32},
    {"id": "VM_4", "cpu": 4, "ram": 12},
    {"id": "VM_5", "cpu": 2, "ram": 8},
    {"id": "VM_6", "cpu": 6, "ram": 16},
    {"id": "VM_7", "cpu": 4, "ram": 16},
    {"id": "VM_8", "cpu": 2, "ram": 8},
    {"id": "VM_9", "cpu": 4, "ram": 12},
]

NUM_SERVERS = len(SERVERS)
NUM_VMS = len(VMS)

# GWO Hyperparameters
PACK_SIZE = 30
MAX_ITER = 80


# =====================================================================
# 2. FITNESS EVALUATION FUNCTION (POWER + SLA CONSTRAINTS)
# =====================================================================
def evaluate_allocation(position):
    """
    Converts a continuous wolf position vector into discrete server IDs,
    calculates total power consumption, and penalizes capacity violations.
    """
    # Discretize continuous positions into server indices [0, NUM_SERVERS - 1]
    mapping = np.clip(np.round(position), 0, NUM_SERVERS - 1).astype(int)

    cpu_used = np.zeros(NUM_SERVERS)
    ram_used = np.zeros(NUM_SERVERS)

    for vm_idx, srv_idx in enumerate(mapping):
        cpu_used[srv_idx] += VMS[vm_idx]["cpu"]
        ram_used[srv_idx] += VMS[vm_idx]["ram"]

    total_power = 0.0
    penalty = 0.0

    for s in range(NUM_SERVERS):
        srv = SERVERS[s]
        if cpu_used[s] > 0 or ram_used[s] > 0:
            # Server is ON: compute linear power based on CPU utilization
            cpu_util = cpu_used[s] / srv["cpu"]
            power = srv["p_idle"] + (srv["p_max"] - srv["p_idle"]) * min(cpu_util, 1.0)
            total_power += power

            # Heavy SLA penalty if CPU or RAM exceeds server capacity
            if cpu_used[s] > srv["cpu"]:
                penalty += 5000.0 * (cpu_used[s] - srv["cpu"])
            if ram_used[s] > srv["ram"]:
                penalty += 5000.0 * (ram_used[s] - srv["ram"])
        # If unused (0 VMs), server enters sleep mode -> 0 Watts

    return total_power + penalty, total_power, mapping


# =====================================================================
# 3. GREY WOLF OPTIMIZER LOOP
# =====================================================================
def optimize_datacenter():
    np.random.seed(42)
    lb, ub = 0.0, float(NUM_SERVERS - 1)

    # Initialize wolf pack randomly
    wolves = np.random.uniform(lb, ub, size=(PACK_SIZE, NUM_VMS))

    alpha_pos, alpha_score = np.zeros(NUM_VMS), float("inf")
    beta_pos, beta_score = np.zeros(NUM_VMS), float("inf")
    delta_pos, delta_score = np.zeros(NUM_VMS), float("inf")

    for t in range(MAX_ITER):
        for i in range(PACK_SIZE):
            wolves[i] = np.clip(wolves[i], lb, ub)
            fitness, _, _ = evaluate_allocation(wolves[i])

            if fitness < alpha_score:
                delta_score, delta_pos = beta_score, beta_pos.copy()
                beta_score, beta_pos = alpha_score, alpha_pos.copy()
                alpha_score, alpha_pos = fitness, wolves[i].copy()
            elif fitness < beta_score:
                delta_score, delta_pos = beta_score, beta_pos.copy()
                beta_score, beta_pos = fitness, wolves[i].copy()
            elif fitness < delta_score:
                delta_score, delta_pos = fitness, wolves[i].copy()

        # Linearly decrease parameter 'a' from 2 to 0
        a = 2.0 * (1.0 - t / MAX_ITER)

        # Update wolf positions using Alpha, Beta, and Delta guidance
        for i in range(PACK_SIZE):
            for d in range(NUM_VMS):
                r1, r2 = np.random.rand(), np.random.rand()
                A1, C1 = 2 * a * r1 - a, 2 * r2
                X1 = alpha_pos[d] - A1 * abs(C1 * alpha_pos[d] - wolves[i][d])

                r1, r2 = np.random.rand(), np.random.rand()
                A2, C2 = 2 * a * r1 - a, 2 * r2
                X2 = beta_pos[d] - A2 * abs(C2 * beta_pos[d] - wolves[i][d])

                r1, r2 = np.random.rand(), np.random.rand()
                A3, C3 = 2 * a * r1 - a, 2 * r2
                X3 = delta_pos[d] - A3 * abs(C3 * delta_pos[d] - wolves[i][d])

                wolves[i][d] = (X1 + X2 + X3) / 3.0

    return evaluate_allocation(alpha_pos)


# =====================================================================
# 4. REPORTING & COMPARISON
# =====================================================================
if __name__ == "__main__":
    # Baseline: Naive Round-Robin placement (spreads 2 VMs across all 5 servers)
    naive_pos = np.array([i % NUM_SERVERS for i in range(NUM_VMS)], dtype=float)
    _, naive_power, _ = evaluate_allocation(naive_pos)

    # Optimized placement via GWO
    best_fitness, opt_power, best_mapping = optimize_datacenter()

    print("=== Data Center VM Consolidation Results (GWO) ===\n")
    print(f"{'Server':<10} | {'Status':<8} | {'CPU Used':<12} | {'RAM Used':<12} | {'Power (W)':<10} | Assigned VMs")
    print("-" * 80)

    active_servers = 0
    for s in range(NUM_SERVERS):
        assigned = [VMS[v]["id"] for v, srv in enumerate(best_mapping) if srv == s]
        c_used = sum(VMS[v]["cpu"] for v, srv in enumerate(best_mapping) if srv == s)
        r_used = sum(VMS[v]["ram"] for v, srv in enumerate(best_mapping) if srv == s)

        if assigned:
            active_servers += 1
            status = "ACTIVE"
            util = c_used / SERVERS[s]["cpu"]
            pwr = SERVERS[s]["p_idle"] + (SERVERS[s]["p_max"] - SERVERS[s]["p_idle"]) * util
        else:
            status = "SLEEP"
            pwr = 0.0

        print(
            f"{SERVERS[s]['name']:<10} | {status:<8} | "
            f"{c_used:>2}/{SERVERS[s]['cpu']:<2} cores | "
            f"{r_used:>2}/{SERVERS[s]['ram']:<2} GB    | "
            f"{pwr:>7.1f} W  | {', '.join(assigned) if assigned else 'None'}"
        )

    print("\n--- Energy Efficiency Summary ---")
    print(f"Naive Round-Robin Power (5 Active Servers) : {naive_power:.1f} W")
    print(f"GWO Optimized Power     ({active_servers} Active Servers) : {opt_power:.1f} W")
    print(f"Power Saved                                : {naive_power - opt_power:.1f} W ({((naive_power - opt_power) / naive_power) * 100:.1f}%)")