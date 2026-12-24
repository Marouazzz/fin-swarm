from utils.state import InvestigationState
from tools.behavioral import get_account_behavior




def behavioral_analyst(state : InvestigationState):
    behavior = get_account_behavior(state['target_tx_id'])
    return {
        "behavioral_result" : behavior
    }