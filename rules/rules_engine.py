def decide_state(chi, slope):
    if chi >= 5:
        return "CRITICAL"
    elif chi >= 3 and slope > 0:
        return "WARNING"
    elif chi >= 2 and slope > 0:
        return "EARLY_WARNING"
    else:
        return "NORMAL"


def decide_action(state):
    return {
        "NORMAL": "No action required",
        "EARLY_WARNING": "Increase inspection frequency",
        "WARNING": "Plan bearing replacement",
        "CRITICAL": "Immediate maintenance required",
    }[state]