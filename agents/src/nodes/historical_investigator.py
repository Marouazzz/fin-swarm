from utils.state import InvestigationState
from tools.historical import get_historical_cases


def historical_investigator(state: InvestigationState) -> dict:
    result = get_historical_cases(state["target_tx_id"])

    return {
        "historical_result": result
    }