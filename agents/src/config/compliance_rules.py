# FinSwarm simulated compliance policies.
# Thresholds are calibrated using the S-FFSD dataset.


# R001 - Transaction Amount Limit
# Based on the 99th percentile of transaction amounts.
MAX_TRANSACTION_AMOUNT = 1900.0
# R002 - Transaction Frequency Limit
# Based on the 99th percentile of transaction frequency
# within a rolling window of 100 time steps.
TIME_WINDOW = 100
MAX_TRANSACTION_COUNT = 15
# R003 - Cumulative Amount Limit
# Based on the 99th percentile of cumulative transaction
# amounts per sender within a rolling window of 100 time steps.
MAX_CUMULATIVE_AMOUNT = 3640.0
# R004 - Restricted Accounts
# Simulated account restrictions for demonstration purposes.
# These accounts are not labeled as restricted in S-FFSD.
RESTRICTED_ACCOUNTS = {
    "S10000",
    "T1001",
}