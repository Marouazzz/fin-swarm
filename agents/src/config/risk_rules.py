# FinSwarm risk scoring policy used by the Report Agent.
# The score is a transparent sum of points, so every risk level can be explained.
# These are simulated policy values. Adjust them here, not in the agent code.

# GNN fraud probability: (minimum probability, points), highest first.
GNN_POINTS = ((0.8, 3), (0.5, 2))

# Compliance violations (R004 is a restricted account).
RULE_POINTS = {"R001": 1, "R002": 1, "R003": 1, "R004": 4}

# Behavioral flags. The three "is_new_*" flags are common for small accounts,
# so together they are worth one point, and only when all three are present.
BEHAVIOR_POINTS = {"is_amount_spike": 1, "is_velocity_burst": 1}
NOVELTY_FLAGS = {"is_new_target", "is_new_location", "is_new_type"}
NOVELTY_POINTS = 1

# Similar historical cases: enough cases, mostly confirmed fraud.
MIN_HISTORICAL_CASES = 3
HISTORICAL_FRAUD_RATIO = 0.5
HISTORICAL_POINTS = 1

# Confirmed fraud directly connected to the sender or the receiver
# within the exposure window.
SENDER_FRAUD_POINTS = 2
RECEIVER_FRAUD_POINTS = 1

# (minimum score, level), highest first.
RISK_LEVELS = ((6, "critical"), (4, "high"), (2, "medium"), (0, "low"))

# An investigation the Critic could not validate is never reported below this level.
UNRESOLVED_MINIMUM_LEVEL = "medium"

# Extreme amount: more than 10 times the R001 limit.
EXTREME_AMOUNT_MULTIPLE = 10
EXTREME_AMOUNT_POINTS = 3