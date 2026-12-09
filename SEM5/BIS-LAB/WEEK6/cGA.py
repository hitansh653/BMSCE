import random
from concurrent.futures import ThreadPoolExecutor

# =====================================================================
# 1. EPIDEMIC NETWORK & cGA CONFIGURATION (INPUTS)
# =====================================================================
DISTRICTS = [
    "Metro_Central", "North_Hub", "East_Port", "South_Valley",
    "West_Tech", "Old_Town", "Airport_Zone", "Suburb_Ring"
]
NUM_DISTRICTS = len(DISTRICTS)

# Initial district populations and initial infected counts
POPULATIONS = [50000, 30000, 25000, 20000, 35000, 15000, 40000, 18000]
INITIAL_INFECTED = [120, 20, 45, 5, 30, 10, 80, 5]

# Inter-district travel transmission matrix (symmetric contact weights)
TRAVEL_MATRIX = [
    [0.00, 0.04, 0.03, 0.02, 0.05, 0.03, 0.06, 0.02],
    [0.04, 0.00, 0.01, 0.00, 0.02, 0.01, 0.02, 0.03],
    [0.03, 0.01, 0.00, 0.02, 0.01, 0.02, 0.04, 0.00],
    [0.02, 0.00, 0.02, 0.00, 0.01, 0.02, 0.01, 0.02],
    [0.05, 0.02, 0.01, 0.01, 0.00, 0.01, 0.04, 0.02],
    [0.03, 0.01, 0.02, 0.02, 0.01, 0.00, 0.01, 0.02],
    [0.06, 0.02, 0.04, 0.01, 0.04, 0.01, 0.00, 0.01],
    [0.02, 0.03, 0.00, 0.02, 0.02, 0.02, 0.01, 0.00],
]

# Disease parameters (SIR Model)
BETA = 0.32            # Base transmission rate
GAMMA = 0.10           # Recovery rate
SIM_DAYS = 30          # Epidemic simulation horizon (days)
MAX_BUDGET = 3.2       # Total intervention units available across 8 districts

# Parallel Cellular GA Hyperparameters
GRID_ROWS, GRID_COLS = 6, 6   # 36 cells on a 2D toroidal grid
GENERATIONS = 50
CROSSOVER_RATE = 0.85
MUTATION_RATE = 0.15


# =====================================================================
# 2. EPIDEMIC SIMULATION & FITNESS EVALUATION (CORE PROCESSING)
# =====================================================================
def normalize_allocation(chromosome):
    """Scales candidate intervention levels so total resource usage <= MAX_BUDGET."""
    clamped = [max(0.0, min(1.0, g)) for g in chromosome]
    total = sum(clamped)
    if total > MAX_BUDGET and total > 0:
        scale = MAX_BUDGET / total
        clamped = [g * scale for g in clamped]
    return clamped


def simulate_disease_spread(chromosome):
    """
    Simulates a multi-region SIR epidemic over SIM_DAYS given district-level
    intervention intensities. Returns (objective_cost, total_infections).
    """
    interventions = normalize_allocation(chromosome)

    S = [POPULATIONS[i] - INITIAL_INFECTED[i] for i in range(NUM_DISTRICTS)]
    I = [float(INITIAL_INFECTED[i]) for i in range(NUM_DISTRICTS)]
    R = [0.0] * NUM_DISTRICTS
    cumulative_infected = sum(INITIAL_INFECTED)

    for _ in range(SIM_DAYS):
        new_S, new_I, new_R = S.copy(), I.copy(), R.copy()

        for i in range(NUM_DISTRICTS):
            # Intervention reduces local transmission up to 80%
            effective_beta = BETA * (1.0 - 0.80 * interventions[i])
            local_force = effective_beta * (I[i] / POPULATIONS[i])

            # Imported infections from connected districts (reduced by both districts' controls)
            travel_force = 0.0
            for j in range(NUM_DISTRICTS):
                if i != j and TRAVEL_MATRIX[j][i] > 0:
                    mobility_factor = (1.0 - 0.70 * interventions[j]) * (1.0 - 0.70 * interventions[i])
                    travel_force += BETA * TRAVEL_MATRIX[j][i] * mobility_factor * (I[j] / POPULATIONS[j])

            newly_infected = min(S[i], S[i] * (local_force + travel_force))
            newly_recovered = GAMMA * I[i]

            new_S[i] -= newly_infected
            new_I[i] += newly_infected - newly_recovered
            new_R[i] += newly_recovered
            cumulative_infected += newly_infected

        S, I, R = new_S, new_I, new_R

    # Objective: Minimize total infections + light penalty for intervention cost
    intervention_cost = 1500.0 * sum(interventions)
    objective_score = cumulative_infected + intervention_cost
    return objective_score, cumulative_infected


# =====================================================================
# 3. PARALLEL CELLULAR GA OPERATORS (TOROIDAL GRID)
# =====================================================================
def get_von_neumann_neighbors(grid, r, c):
    """Fetches 4 orthogonal neighbors on a wrap-around (toroidal) 2D grid."""
    return [
        grid[(r - 1) % GRID_ROWS][c],  # North
        grid[(r + 1) % GRID_ROWS][c],  # South
        grid[r][(c - 1) % GRID_COLS],  # West
        grid[r][(c + 1) % GRID_COLS],  # East
    ]


def blend_crossover(p1, p2):
    """Arithmetic recombination between central cell and selected neighbor."""
    if random.random() < CROSSOVER_RATE:
        alpha = random.random()
        return [alpha * g1 + (1.0 - alpha) * g2 for g1, g2 in zip(p1, p2)]
    return p1.copy()


def mutate(chromosome):
    """Gaussian perturbation within [0.0, 1.0] bounds."""
    for i in range(NUM_DISTRICTS):
        if random.random() < MUTATION_RATE:
            chromosome[i] += random.gauss(0, 0.15)
            chromosome[i] = max(0.0, min(1.0, chromosome[i]))
    return chromosome


def evolve_cell(args):
    """Independent cell update executed in parallel across threads."""
    grid, fitness_grid, r, c = args
    current_chrom = grid[r][c]
    current_fit = fitness_grid[r][c]

    # Gather local neighborhood coordinates and pick best neighbor via binary tournament
    neighbor_coords = [
        ((r - 1) % GRID_ROWS, c),
        ((r + 1) % GRID_ROWS, c),
        (r, (c - 1) % GRID_COLS),
        (r, (c + 1) % GRID_COLS),
    ]
    n1, n2 = random.sample(neighbor_coords, 2)
    mate_r, mate_c = n1 if fitness_grid[n1[0]][n1[1]] < fitness_grid[n2[0]][n2[1]] else n2
    mate_chrom = grid[mate_r][mate_c]

    # Crossover, mutate, and evaluate offspring
    offspring = mutate(blend_crossover(current_chrom, mate_chrom))
    offspring_fit, _ = simulate_disease_spread(offspring)

    # Local elitism: replace cell only if offspring improves or matches fitness
    if offspring_fit <= current_fit:
        return offspring, offspring_fit
    return current_chrom, current_fit


# =====================================================================
# 4. MAIN PARALLEL EXECUTION LOOP
# =====================================================================
def run_disease_cga():
    random.seed(42)

    # Initialize 2D toroidal population grid
    grid = [
        [[random.uniform(0.0, 0.6) for _ in range(NUM_DISTRICTS)] for _ in range(GRID_COLS)]
        for _ in range(GRID_ROWS)
    ]

    with ThreadPoolExecutor() as executor:
        # Initial parallel fitness evaluation
        init_tasks = [grid[r][c] for r in range(GRID_ROWS) for c in range(GRID_COLS)]
        init_results = list(executor.map(simulate_disease_spread, init_tasks))
        fitness_grid = [
            [init_results[r * GRID_COLS + c][0] for c in range(GRID_COLS)]
            for r in range(GRID_ROWS)
        ]

        # Synchronous generational evolution
        for _ in range(GENERATIONS):
            tasks = [(grid, fitness_grid, r, c) for r in range(GRID_ROWS) for c in range(GRID_COLS)]
            updated = list(executor.map(evolve_cell, tasks))

            for idx, (chrom, fit) in enumerate(updated):
                r, c = divmod(idx, GRID_COLS)
                grid[r][c] = chrom
                fitness_grid[r][c] = fit

    # Extract global best cell across the grid
    best_chrom = None
    best_score = float("inf")
    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            if fitness_grid[r][c] < best_score:
                best_score = fitness_grid[r][c]
                best_chrom = grid[r][c]

    return normalize_allocation(best_chrom)


if __name__ == "__main__":
    # Compare Baseline (No Intervention) vs. Uniform Allocation vs. Parallel cGA
    _, no_control_inf = simulate_disease_spread([0.0] * NUM_DISTRICTS)
    uniform_plan = [MAX_BUDGET / NUM_DISTRICTS] * NUM_DISTRICTS
    _, uniform_inf = simulate_disease_spread(uniform_plan)

    optimal_plan = run_disease_cga()
    _, opt_inf = simulate_disease_spread(optimal_plan)

    print("=== Disease Spread Optimization (Parallel Cellular GA) ===\n")
    print(f"{'District':<15} | {'Population':<10} | {'Init Cases':<10} | {'Optimal Control Level'}")
    print("-" * 65)
    for name, pop, init_c, ctrl in zip(DISTRICTS, POPULATIONS, INITIAL_INFECTED, optimal_plan):
        print(f"{name:<15} | {pop:<10} | {init_c:<10} | {ctrl * 100:>6.1f}%")

    print("\n--- 30-Day Outbreak Impact Summary ---")
    print(f"No Intervention Total Cases        : {int(no_control_inf):,}")
    print(f"Uniform Budget Split Total Cases   : {int(uniform_inf):,}")
    print(f"Parallel cGA Optimized Total Cases : {int(opt_inf):,}")
    print(f"Total Budget Utilized              : {sum(optimal_plan):.2f} / {MAX_BUDGET:.2f} units")