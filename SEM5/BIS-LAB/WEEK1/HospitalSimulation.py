import random

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
NURSES = ["Nurse_A", "Nurse_B", "Nurse_C"]
NUM_DAYS = len(DAYS)
NUM_NURSES = len(NURSES)

POP_SIZE = 20
MAX_GENERATIONS = 50
CROSSOVER_RATE = 0.8
MUTATION_RATE = 0.15
ELITISM_COUNT = 2


def count_consecutive_conflicts(individual):
    """Count adjacent identical assignments."""
    return sum(
        1
        for i in range(len(individual) - 1)
        if individual[i] == individual[i + 1]
    )


def calculate_fitness(individual):
    """Fitness approaches 1.0 as conflicts reach 0."""
    conflicts = count_consecutive_conflicts(individual)
    return 1.0 / (1.0 + conflicts)


def create_individual():
    return [random.randint(0, NUM_NURSES - 1) for _ in range(NUM_DAYS)]


def tournament_selection(population, k=3):
    selected = random.sample(population, k)
    return max(selected, key=calculate_fitness)


def crossover(parent1, parent2):
    if random.random() < CROSSOVER_RATE:
        pt = random.randint(1, NUM_DAYS - 1)
        return parent1[:pt] + parent2[pt:], parent2[:pt] + parent1[pt:]
    return parent1.copy(), parent2.copy()


def mutate(individual):
    for i in range(len(individual)):
        if random.random() < MUTATION_RATE:
            # Pick a different nurse
            choices = [n for n in range(NUM_NURSES) if n != individual[i]]
            individual[i] = random.choice(choices)
    return individual


def run_nurse_rostering_ga():
    # 1. Initialize Population
    population = [create_individual() for _ in range(POP_SIZE)]

    print(f"{'Gen':<5} | {'Best Fitness':<12} | {'Avg Fitness':<12} | Best Conflicts")
    print("-" * 52)

    for gen in range(MAX_GENERATIONS):
        # Sort by fitness descending
        population.sort(key=calculate_fitness, reverse=True)

        best_ind = population[0]
        best_fit = calculate_fitness(best_ind)
        avg_fit = sum(calculate_fitness(ind) for ind in population) / POP_SIZE
        best_conflicts = count_consecutive_conflicts(best_ind)

        if gen % 5 == 0 or best_fit == 1.0:
            print(
                f"{gen:<5} | {best_fit:<12.4f} | {avg_fit:<12.4f} | {best_conflicts}"
            )

        # Check termination condition
        if best_fit == 1.0:
            print(f"\nOptimal conflict-free roster found at generation {gen}!")
            return best_ind

        # Elitism: carry forward best individuals
        new_pop = [population[i].copy() for i in range(ELITISM_COUNT)]

        # Reproduce
        while len(new_pop) < POP_SIZE:
            p1 = tournament_selection(population)
            p2 = tournament_selection(population)
            c1, c2 = crossover(p1, p2)
            new_pop.append(mutate(c1))
            if len(new_pop) < POP_SIZE:
                new_pop.append(mutate(c2))

        population = new_pop

    population.sort(key=calculate_fitness, reverse=True)
    return population[0]


if __name__ == "__main__":
    best_schedule = run_nurse_rostering_ga()

    print("\n--- Final Weekly Nurse Roster ---")
    for day, nurse_idx in zip(DAYS, best_schedule):
        print(f"{day}: {NURSES[nurse_idx]}")
    print(f"Total Consecutive Violations: {count_consecutive_conflicts(best_schedule)}")