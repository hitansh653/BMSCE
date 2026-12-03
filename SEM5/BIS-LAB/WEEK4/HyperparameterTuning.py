import math
import warnings
import numpy as np
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import cross_val_score
from xgboost import XGBClassifier

# Suppress routine XGBoost/sklearn UserWarnings for clean output
warnings.filterwarnings("ignore", category=UserWarning)

# =====================================================================
# 1. INPUT & CONFIGURATION SECTION
# =====================================================================
# Load binary classification dataset (569 samples, 30 features)
X, y = load_breast_cancer(return_X_y=True)

# Hyperparameter search bounds:
# Dim 0: max_depth     (Discrete int)     : [3, 9]
# Dim 1: learning_rate (Continuous float) : [0.01, 0.30]
# Dim 2: n_estimators  (Discrete int)     : [50, 200]
# Dim 3: subsample     (Continuous float) : [0.60, 1.00]
BOUNDS = np.array([
    [3.0, 9.0],
    [0.01, 0.30],
    [50.0, 200.0],
    [0.60, 1.00],
])

# Cuckoo Search Algorithm Parameters
N_NESTS = 10   # Population size (candidate hyperparameter sets)
MAX_ITER = 12  # Total generations / iterations
PA = 0.25      # Discovery / abandonment probability
ALPHA = 0.05   # Step size scaling factor
BETA = 1.5     # Lévy flight distribution exponent


# =====================================================================
# 2. CORE PROCESSING / FITNESS EVALUATION FUNCTION
# =====================================================================
def evaluate_fitness(nest):
    """
    Decodes a candidate nest vector into XGBoost hyperparameters,
    evaluates the model via 3-fold cross-validation, and returns
    (error_rate, mean_accuracy).
    """
    depth = int(np.round(nest[0]))
    lr = float(nest[1])
    n_est = int(np.round(nest[2]))
    subsample = float(nest[3])

    model = XGBClassifier(
        max_depth=depth,
        learning_rate=lr,
        n_estimators=n_est,
        subsample=subsample,
        eval_metric="logloss",
        random_state=42,
    )

    scores = cross_val_score(model, X, y, cv=3, scoring="accuracy")
    mean_acc = float(np.mean(scores))

    # Cuckoo Search minimizes the objective function (classification error)
    error_rate = 1.0 - mean_acc
    return error_rate, mean_acc


def levy_flight(beta, dim):
    """Generates Mantegna's heavy-tailed random jump step."""
    num = math.gamma(1 + beta) * math.sin(math.pi * beta / 2)
    den = math.gamma((1 + beta) / 2) * beta * (2 ** ((beta - 1) / 2))
    sigma_u = (num / den) ** (1 / beta)

    u = np.random.normal(0, sigma_u, size=dim)
    v = np.random.normal(0, 1.0, size=dim)
    return u / (np.abs(v) ** (1 / beta))


# =====================================================================
# 3. CUCKOO SEARCH OPTIMIZATION LOOP
# =====================================================================
def run_cuckoo_search():
    np.random.seed(42)
    dim = len(BOUNDS)
    lb, ub = BOUNDS[:, 0], BOUNDS[:, 1]

    # Initialize nests randomly within bounds
    nests = np.random.uniform(lb, ub, size=(N_NESTS, dim))
    fitness = np.zeros(N_NESTS)
    accuracies = np.zeros(N_NESTS)

    for i in range(N_NESTS):
        fitness[i], accuracies[i] = evaluate_fitness(nests[i])

    best_idx = int(np.argmin(fitness))
    best_nest = nests[best_idx].copy()
    best_fit = fitness[best_idx]
    best_acc = accuracies[best_idx]

    for _ in range(MAX_ITER):
        # Step A: Lévy flight global exploration
        i = np.random.randint(0, N_NESTS)
        step = levy_flight(BETA, dim)
        new_nest = nests[i] + ALPHA * step * (nests[i] - best_nest)
        new_nest = np.clip(new_nest, lb, ub)

        new_fit, new_acc = evaluate_fitness(new_nest)
        j = np.random.randint(0, N_NESTS)
        if new_fit < fitness[j]:
            nests[j] = new_nest
            fitness[j] = new_fit
            accuracies[j] = new_acc

        # Step B: Abandonment of inferior nests with probability PA
        abandon_mask = np.random.rand(N_NESTS) < PA
        r1 = np.random.permutation(N_NESTS)
        r2 = np.random.permutation(N_NESTS)
        step_abandon = np.random.rand() * (nests[r1] - nests[r2])
        replaced = nests + step_abandon * abandon_mask[:, np.newaxis]
        replaced = np.clip(replaced, lb, ub)

        for k in range(N_NESTS):
            if abandon_mask[k]:
                cand_fit, cand_acc = evaluate_fitness(replaced[k])
                if cand_fit < fitness[k]:
                    nests[k] = replaced[k]
                    fitness[k] = cand_fit
                    accuracies[k] = cand_acc

        # Update global best solution
        current_best = int(np.argmin(fitness))
        if fitness[current_best] < best_fit:
            best_fit = fitness[current_best]
            best_acc = accuracies[current_best]
            best_nest = nests[current_best].copy()

    return best_nest, best_acc


# =====================================================================
# 4. EXECUTION & FINAL OUTPUT
# =====================================================================
if __name__ == "__main__":
    best_params, top_acc = run_cuckoo_search()

    opt_depth = int(np.round(best_params[0]))
    opt_lr = float(best_params[1])
    opt_n_est = int(np.round(best_params[2]))
    opt_subsample = float(best_params[3])

    print("--- Optimized XGBoost Hyperparameters ---")
    print(f"max_depth          : {opt_depth}")
    print(f"learning_rate      : {opt_lr:.4f}")
    print(f"n_estimators       : {opt_n_est}")
    print(f"subsample          : {opt_subsample:.4f}")
    print(f"Validation Accuracy: {top_acc * 100:.2f}%")