import random

# -------------------------------------------------------------
# 1. Network Topology Definition (Optical Mesh Network)
# Nodes: A, B, C, D, E, F
# Edges: (u, v): {'latency': ms, 'capacity': Gbps, 'load': Gbps}
# -------------------------------------------------------------
NODES = ['A', 'B', 'C', 'D', 'E', 'F']

LINKS = {
    ('A', 'B'): {'latency': 5.0,  'capacity': 100.0, 'load': 0.0},
    ('A', 'C'): {'latency': 8.0,  'capacity': 100.0, 'load': 0.0},
    ('B', 'C'): {'latency': 3.0,  'capacity': 60.0,  'load': 0.0},
    ('B', 'D'): {'latency': 7.0,  'capacity': 80.0,  'load': 0.0},
    ('C', 'E'): {'latency': 6.0,  'capacity': 80.0,  'load': 0.0},
    ('D', 'F'): {'latency': 4.0,  'capacity': 100.0, 'load': 0.0},
    ('E', 'D'): {'latency': 2.0,  'capacity': 50.0,  'load': 0.0},
    ('E', 'F'): {'latency': 9.0,  'capacity': 100.0, 'load': 0.0},
}

# ACO Hyperparameters
N_ANTS = 15
ALPHA = 1.0       # Weight of historical pheromone trail
BETA = 2.0        # Weight of load-aware heuristic
RHO = 0.2         # Pheromone evaporation rate
INITIAL_PHERO = 1.0

# Initialize uniform pheromone table
pheromones = {edge: INITIAL_PHERO for edge in LINKS}


def get_neighbors(node):
    """Find outgoing optical links from a given node."""
    return [v for (u, v) in LINKS.keys() if u == node]


def heuristic(u, v):
    """
    Load-balancing heuristic:
    Combines available bandwidth with link propagation delay.
    """
    edge_data = LINKS[(u, v)]
    available_bw = max(1.0, edge_data['capacity'] - edge_data['load'])
    delay = edge_data['latency']
    return available_bw / delay


def select_next_hop(current, destination, visited):
    """Ant probabilistically chooses next hop based on pheromones and congestion."""
    neighbors = [n for n in get_neighbors(current) if n not in visited]
    if not neighbors:
        return None

    weights = []
    for next_node in neighbors:
        tau = pheromones[(current, next_node)] ** ALPHA
        eta = heuristic(current, next_node) ** BETA
        weights.append(tau * eta)

    total = sum(weights)
    if total == 0:
        return random.choice(neighbors)
    
    probabilities = [w / total for w in weights]
    return random.choices(neighbors, weights=probabilities)[0]


def find_path_aco(source, destination):
    """Colony of artificial ants explores paths from source to destination."""
    global pheromones
    candidate_paths = []

    for _ in range(N_ANTS):
        path = [source]
        visited = {source}
        current = source

        while current != destination:
            nxt = select_next_hop(current, destination, visited)
            if nxt is None:
                path = None
                break  # Dead-end
            path.append(nxt)
            visited.add(nxt)
            current = nxt

        if path and path[-1] == destination:
            # Path cost = total latency + penalty for high link utilization
            cost = 0.0
            for i in range(len(path) - 1):
                u, v = path[i], path[i + 1]
                utilization = LINKS[(u, v)]['load'] / LINKS[(u, v)]['capacity']
                cost += LINKS[(u, v)]['latency'] * (1.0 + 2.0 * utilization)
            candidate_paths.append((path, cost))

    if not candidate_paths:
        return None

    # Sort paths by effective cost (lowest delay/congestion first)
    candidate_paths.sort(key=lambda x: x[1])
    best_path, _ = candidate_paths[0]

    # Evaporate pheromones
    for edge in pheromones:
        pheromones[edge] *= (1.0 - RHO)

    # Deposit pheromones along candidate paths
    for path, cost in candidate_paths:
        deposit = 100.0 / cost
        for i in range(len(path) - 1):
            edge = (path[i], path[i + 1])
            pheromones[edge] += deposit

    return best_path


def route_traffic_demands(demands):
    """Simulate streaming traffic demands over the mesh network."""
    print("--- Simulating Traffic Allocation & Load Balancing ---")
    
    for packet_id, (src, dst, demand_gbps) in enumerate(demands, 1):
        chosen_path = find_path_aco(src, dst)
        
        if chosen_path:
            # Allocate traffic along chosen path
            for i in range(len(chosen_path) - 1):
                edge = (chosen_path[i], chosen_path[i + 1])
                LINKS[edge]['load'] += demand_gbps

            path_str = " -> ".join(chosen_path)
            print(f"Packet #{packet_id} ({demand_gbps:>4.1f} Gbps): {src} -> {dst} | Routed via: {path_str}")
        else:
            print(f"Packet #{packet_id}: Routing Failed (No feasible path)")

    print("\n--- Final Link Utilizations ---")
    print(f"{'Link':<10} | {'Load / Capacity (Gbps)':<24} | {'Utilization'}")
    print("-" * 50)
    for edge, data in LINKS.items():
        util = (data['load'] / data['capacity']) * 100
        edge_label = f"{edge[0]} -> {edge[1]}"
        print(f"{edge_label:<10} | {data['load']:>5.1f} / {data['capacity']:<5.1f} Gbps         | {util:>5.1f}%")


if __name__ == "__main__":
    # Sequence of incoming traffic demands: (Source, Destination, Bandwidth in Gbps)
    traffic = [
        ('A', 'F', 25.0),
        ('A', 'F', 30.0),
        ('A', 'F', 35.0),
        ('A', 'F', 20.0),
        ('A', 'F', 25.0),
    ]

    route_traffic_demands(traffic)