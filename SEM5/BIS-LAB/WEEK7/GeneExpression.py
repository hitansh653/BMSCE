import random

# =====================================================================
# 1. URBAN GRID & GEP CONFIGURATION (INPUTS)
# =====================================================================
GRID_SIZE = 6
ZONES = ["R", "C", "I", "G"]  # Residential, Commercial, Industrial, Green Park
ZONE_NAMES = {
    "R": "Residential",
    "C": "Commercial",
    "I": "Industrial",
    "G": "Green Park",
}

# Target city-wide zoning proportions (must sum to 1.0)
TARGET_RATIOS = {"R": 0.40, "C": 0.25, "I": 0.15, "G": 0.20}

# GEP Structural Parameters
FUNCTIONS = {"+": 2, "-": 2, "*": 2}
TERMINALS = ["T", "D", "E", "0.5"]  # Transit, Density, EnvSensitivity, Constant
MAX_ARITY = max(FUNCTIONS.values())

HEAD_LEN = 4
TAIL_LEN = HEAD_LEN * (MAX_ARITY - 1) + 1  # t = 4*(2-1) + 1 = 5
GENE_LEN = HEAD_LEN + TAIL_LEN             # 9 symbols per gene
NUM_GENES = len(ZONES)                     # 4 genes per multigenic chromosome

POP_SIZE = 50
GENERATIONS = 80
MUTATION_RATE = 0.12
CROSSOVER_RATE = 0.80
TRANSPOSITION_RATE = 0.15


def generate_city_features(size):
    """Creates a synthetic 6x6 city with a central hub, transit corridor, and river edge."""
    random.seed(42)
    grid = []
    center = (size - 1) / 2.0
    for r in range(size):
        row = []
        for c in range(size):
            dist_center = ((r - center) ** 2 + (c - center) ** 2) ** 0.5 / center
            # Transit accessibility is high along row 2 and col 2
            transit = 0.9 if (r == 2 or c == 2) else round(max(0.1, 0.8 - 0.5 * dist_center), 2)
            # Population density peaks near the city center
            density = round(max(0.1, 1.0 - 0.75 * dist_center), 2)
            # Environmental sensitivity is highest along the southern/eastern edge (riverfront)
            env = round(min(1.0, (r + c) / (2.0 * (size - 1))), 2)
            row.append({"T": transit, "D": density, "E": env})
        grid.append(row)
    return grid


CITY_PARCELS = generate_city_features(GRID_SIZE)


# =====================================================================
# 2. KARVA DECODER & EXPRESSION TREE EVALUATOR
# =====================================================================
class Node:
    def __init__(self, symbol):
        self.symbol = symbol
        self.children = []


def decode_karva(gene):
    """Decodes a single linear Karva gene into an Expression Tree (breadth-first)."""
    root = Node(gene[0])
    queue = [root]
    idx = 1
    while queue and idx < len(gene):
        curr = queue.pop(0)
        arity = FUNCTIONS.get(curr.symbol, 0)
        for _ in range(arity):
            if idx < len(gene):
                child = Node(gene[idx])
                curr.children.append(child)
                queue.append(child)
                idx += 1
    return root


def eval_tree(node, features):
    """Evaluates an Expression Tree using a parcel's (T, D, E) attributes."""
    sym = node.symbol
    if sym == "+":
        return eval_tree(node.children[0], features) + eval_tree(node.children[1], features)
    elif sym == "-":
        return eval_tree(node.children[0], features) - eval_tree(node.children[1], features)
    elif sym == "*":
        return eval_tree(node.children[0], features) * eval_tree(node.children[1], features)
    elif sym in features:
        return features[sym]
    return float(sym)


def tree_to_formula(node):
    """Converts a decoded Expression Tree into a human-readable equation."""
    if not node.children:
        return node.symbol
    left = tree_to_formula(node.children[0])
    right = tree_to_formula(node.children[1])
    return f"({left} {node.symbol} {right})"


# =====================================================================
# 3. URBAN LAND-USE SIMULATION & MULTI-OBJECTIVE FITNESS
# =====================================================================
def generate_zoning_map(chromosome):
    """Expresses the 4 genes into 4 utility trees and zones every city parcel."""
    trees = [decode_karva(gene) for gene in chromosome]
    zoning_map = []
    for r in range(GRID_SIZE):
        row_zones = []
        for c in range(GRID_SIZE):
            feats = CITY_PARCELS[r][c]
            scores = [eval_tree(tree, feats) for tree in trees]
            best_zone = ZONES[scores.index(max(scores))]
            row_zones.append(best_zone)
        zoning_map.append(row_zones)
    return zoning_map


def evaluate_urban_fitness(chromosome):
    """
    Scores an urban zoning map based on:
    1. Site Suitability (matching parcel features to ideal zone requirements)
    2. Spatial Compactness (rewarding adjacent compatible zones)
    3. Land-Use Conflict Penalty (penalizing Industrial next to Residential/Green)
    4. Urban Quota Balance (penalizing deviation from city master-plan ratios)
    """
    zmap = generate_zoning_map(chromosome)
    suitability_score = 0.0
    compactness_bonus = 0.0
    conflict_penalty = 0.0
    counts = {z: 0 for z in ZONES}

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            z = zmap[r][c]
            f = CITY_PARCELS[r][c]
            counts[z] += 1

            # 1. Domain suitability per parcel
            if z == "R":    # Residential wants good density & low environmental fragility
                suitability_score += (1.2 * f["D"] + 0.8 * f["T"] - 0.6 * f["E"])
            elif z == "C":  # Commercial thrives on peak transit & high density
                suitability_score += (1.5 * f["T"] + 1.3 * f["D"] - 0.5 * f["E"])
            elif z == "I":  # Industrial needs transit access, low density & low env sensitivity
                suitability_score += (1.2 * f["T"] - 1.2 * f["D"] - 1.3 * f["E"])
            elif z == "G":  # Green Park belongs in high environmental sensitivity zones
                suitability_score += (1.8 * f["E"] - 0.4 * f["T"])

            # 2 & 3. Check 4-connected neighbors (North, South, East, West)
            for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nr, nc = r + dr, c + dc
                if 0 <= nr < GRID_SIZE and 0 <= nc < GRID_SIZE:
                    nz = zmap[nr][nc]
                    if nz == z:
                        compactness_bonus += 0.25  # Reward contiguous zoning blocks
                    if (z == "I" and nz in ("R", "G")) or (nz == "I" and z in ("R", "G")):
                        conflict_penalty += 1.50   # Heavy penalty for industrial-residential clash

    # 4. Master-plan zoning quota deviation penalty
    total_parcels = GRID_SIZE * GRID_SIZE
    quota_penalty = 0.0
    for z in ZONES:
        actual_ratio = counts[z] / total_parcels
        quota_penalty += 25.0 * abs(actual_ratio - TARGET_RATIOS[z])

    return suitability_score + compactness_bonus - conflict_penalty - quota_penalty


# =====================================================================
# 4. MULTIGENIC GEP OPERATORS
# =====================================================================
def create_gene():
    func_and_term = list(FUNCTIONS.keys()) + TERMINALS
    head = [random.choice(func_and_term) for _ in range(HEAD_LEN)]
    tail = [random.choice(TERMINALS) for _ in range(TAIL_LEN)]
    return head + tail


def create_chromosome():
    return [create_gene() for _ in range(NUM_GENES)]


def mutate(chrom):
    func_and_term = list(FUNCTIONS.keys()) + TERMINALS
    new_chrom = [g.copy() for g in chrom]
    for g in new_chrom:
        for i in range(GENE_LEN):
            if random.random() < MUTATION_RATE:
                if i < HEAD_LEN:
                    g[i] = random.choice(func_and_term)
                else:
                    g[i] = random.choice(TERMINALS)
    return new_chrom


def gene_crossover(p1, p2):
    """Swaps genes and performs one-point crossover within genes."""
    if random.random() < CROSSOVER_RATE:
        c1, c2 = [], []
        for g1, g2 in zip(p1, p2):
            pt = random.randint(1, GENE_LEN - 1)
            c1.append(g1[:pt] + g2[pt:])
            c2.append(g2[:pt] + g1[pt:])
        return c1, c2
    return [g.copy() for g in p1], [g.copy() for g in p2]


def transpose_is(chrom):
    """Insertion Sequence (IS) transposition within each gene's head."""
    new_chrom = [g.copy() for g in chrom]
    for g in new_chrom:
        if random.random() < TRANSPOSITION_RATE:
            length = random.randint(1, 2)
            src = random.randint(0, GENE_LEN - length)
            target = random.randint(1, HEAD_LEN - 1)
            frag = g[src : src + length]
            new_head = g[:target] + frag + g[target:HEAD_LEN]
            g[:HEAD_LEN] = new_head[:HEAD_LEN]
    return new_chrom


def tournament_select(pop, fitnesses, k=3):
    candidates = random.sample(range(len(pop)), k)
    best_idx = max(candidates, key=lambda idx: fitnesses[idx])
    return pop[best_idx]


# =====================================================================
# 5. MAIN EVOLUTIONARY EXECUTION
# =====================================================================
def run_urban_gep():
    random.seed(42)
    population = [create_chromosome() for _ in range(POP_SIZE)]

    for gen in range(GENERATIONS):
        fitnesses = [evaluate_urban_fitness(ind) for ind in population]
        best_idx = max(range(POP_SIZE), key=lambda i: fitnesses[i])
        best_ind = population[best_idx]

        new_pop = [[g.copy() for g in best_ind]]  # Elitism
        while len(new_pop) < POP_SIZE:
            p1 = tournament_select(population, fitnesses)
            p2 = tournament_select(population, fitnesses)
            c1, c2 = gene_crossover(p1, p2)
            c1 = transpose_is(mutate(c1))
            c2 = transpose_is(mutate(c2))
            new_pop.append(c1)
            if len(new_pop) < POP_SIZE:
                new_pop.append(c2)
        population = new_pop

    final_fitnesses = [evaluate_urban_fitness(ind) for ind in population]
    winner = population[max(range(POP_SIZE), key=lambda i: final_fitnesses[i])]
    return winner, max(final_fitnesses)


if __name__ == "__main__":
    best_chrom, best_score = run_urban_gep()
    optimal_map = generate_zoning_map(best_chrom)

    print("=== Urban Land-Use Optimization via Gene Expression Programming ===\n")
    print("1. Discovered Symbolic Suitability Rules (Decoded Expression Trees):")
    for z, gene in zip(ZONES, best_chrom):
        formula = tree_to_formula(decode_karva(gene))
        print(f"   [{z}] {ZONE_NAMES[z]:<12} Score = {formula}")

    print("\n2. Optimized 6x6 Urban Master Plan Grid:")
    print("     " + "  ".join(f"C{c}" for c in range(GRID_SIZE)))
    print("   +" + "---" * GRID_SIZE)
    for r in range(GRID_SIZE):
        row_str = "  ".join(optimal_map[r])
        print(f"R{r} |  {row_str}")

    print("\n3. Master-Plan Land Distribution:")
    total = GRID_SIZE * GRID_SIZE
    for z in ZONES:
        cnt = sum(row.count(z) for row in optimal_map)
        pct = (cnt / total) * 100
        target_pct = TARGET_RATIOS[z] * 100
        print(f"   {ZONE_NAMES[z]:<12} ({z}): {cnt:>2}/{total} parcels ({pct:>5.1f}% | Target: {target_pct:>4.1f}%)")

    print(f"\nFinal Multi-Objective Fitness Score: {best_score:.2f}")