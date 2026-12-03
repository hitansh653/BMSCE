import random

# Vehicle Monitoring and Traffic Signal Optimization using PSO
random.seed(42)

# Vehicle counts detected on four roads
roads = ["North", "South", "East", "West"]
vehicles = [40, 25, 60, 15]

# Traffic signal settings
CYCLE_TIME = 120
MIN_GREEN = 10
MAX_GREEN = 60
N = len(roads)

# Convert particle priorities into valid green-light times
def get_green_times(position):
    green = [MIN_GREEN] * N
    remaining = CYCLE_TIME - MIN_GREEN * N
    active = list(range(N))
    weights = [max(0.01, x) for x in position]

    # Distribute remaining time, respecting the maximum
    while remaining > 1e-9 and active:
        total_weight = sum(weights[i] for i in active)
        capped = []

        for i in active:
            share = remaining * weights[i] / total_weight
            capacity = MAX_GREEN - green[i]

            if share >= capacity:
                capped.append(i)

        if not capped:
            for i in active:
                green[i] += remaining * weights[i] / total_weight
            remaining = 0
        else:
            for i in capped:
                capacity = MAX_GREEN - green[i]
                green[i] += capacity
                remaining -= capacity
                active.remove(i)

    return green


# Objective function: lower score means less congestion
def congestion_score(position):
    green = get_green_times(position)

    # Simplified congestion estimate
    return sum(vehicles[i] / green[i] for i in range(N))


# PSO parameters
particles = 30
iterations = 100
w = 0.5
c1 = 1.5
c2 = 1.5

# Initialize particle priorities and velocities
positions = [
    [random.uniform(0.1, 1) for _ in range(N)]
    for _ in range(particles)
]

velocities = [
    [random.uniform(-0.1, 0.1) for _ in range(N)]
    for _ in range(particles)
]

# Personal bests
pbest = [p.copy() for p in positions]
pbest_scores = [congestion_score(p) for p in positions]

# Global best
best_index = pbest_scores.index(min(pbest_scores))
gbest = pbest[best_index].copy()
gbest_score = pbest_scores[best_index]

# Run PSO
for iteration in range(iterations):
    for i in range(particles):
        for j in range(N):
            r1 = random.random()
            r2 = random.random()

            # Update velocity
            velocities[i][j] = (
                w * velocities[i][j]
                + c1 * r1 * (pbest[i][j] - positions[i][j])
                + c2 * r2 * (gbest[j] - positions[i][j])
            )

            # Update particle priority
            positions[i][j] += velocities[i][j]
            positions[i][j] = max(0.01, min(1.0, positions[i][j]))

        score = congestion_score(positions[i])

        # Update personal best (minimization)
        if score < pbest_scores[i]:
            pbest[i] = positions[i].copy()
            pbest_scores[i] = score

        # Update global best
        if score < gbest_score:
            gbest = positions[i].copy()
            gbest_score = score

# Compare equal timing with optimized timing
equal_green = [CYCLE_TIME / N] * N
optimized_green = get_green_times(gbest)

print("VEHICLE MONITORING SYSTEM")
print("=" * 55)
print("Total signal cycle:", CYCLE_TIME, "seconds")

print("\nOptimized Traffic Signal Plan")
for i in range(N):
    print(
        f"{roads[i]} Road: {vehicles[i]} vehicles, "
        f"Green time: {optimized_green[i]:.1f} seconds"
    )

print("\nEqual timing congestion score:",
      round(sum(vehicles[i] / equal_green[i]
                for i in range(N)), 3))

print("Optimized congestion score:",
      round(congestion_score(gbest), 3))

print("\nTotal allocated green time:",
      round(sum(optimized_green), 2), "seconds")