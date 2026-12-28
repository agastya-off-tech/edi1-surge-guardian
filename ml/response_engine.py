
# --------------------------------------------------
# RESPONSE ENGINE
# Converts ML predictions into recommended actions.
# --------------------------------------------------


def generate_response(inference_result):
    """
    Takes the output of predict_window()
    and recommends an appropriate response.
    """

    prediction = inference_result.get("prediction")
    uncertain = inference_result.get("uncertain", False)
    anomaly = inference_result.get("anomaly", False)

    # ------------------------------------------------
    # 1. UNCERTAIN PREDICTIONS
    # ------------------------------------------------

    if uncertain:
        return {
            "action": "MONITOR",
            "severity": "WARNING",
            "message": (
                "Prediction is uncertain. Monitor traffic "
                "and collect more data before taking action."
            ),
            "recommended_steps": [
                "Monitor request rate and traffic patterns",
                "Check IP and URL entropy",
                "Review model probabilities",
                "Escalate for human investigation if needed",
            ],
        }

    # ------------------------------------------------
    # 2. NORMAL TRAFFIC
    # ------------------------------------------------

    if prediction == "Normal":
        return {
            "action": "ALLOW",
            "severity": "LOW",
            "message": "Traffic appears normal. Allow requests.",
            "recommended_steps": [
                "Continue normal traffic processing",
                "Keep monitoring traffic metrics",
            ],
        }

    # ------------------------------------------------
    # 3. FLASH CROWD
    # ------------------------------------------------

    elif prediction == "Flash_Crowd":
        return {
            "action": "SCALE",
            "severity": "MEDIUM",
            "message": (
                "High legitimate traffic detected. "
                "Scale resources to handle the increased load."
            ),
            "recommended_steps": [
                "Increase server capacity",
                "Enable load balancing",
                "Use caching where possible",
                "Monitor server response times",
            ],
        }

    # ------------------------------------------------
    # 4. DDOS ATTACK
    # ------------------------------------------------

    elif prediction == "DDoS":
        return {
            "action": "RATE_LIMIT_AND_PROTECT",
            "severity": "CRITICAL",
            "message": (
                "Potential DDoS traffic detected. "
                "Apply protective traffic controls."
            ),
            "recommended_steps": [
                "Apply rate limiting",
                "Enable protective filtering",
                "Monitor suspicious traffic sources",
                "Alert the security team",
            ],
        }

    # ------------------------------------------------
    # 5. UNKNOWN PREDICTION
    # ------------------------------------------------

    return {
        "action": "MONITOR",
        "severity": "WARNING",
        "message": "Unknown prediction. Human review is recommended.",
        "recommended_steps": [
            "Inspect incoming traffic",
            "Review model output",
        ],
    }


# --------------------------------------------------
# QUICK TEST
# --------------------------------------------------
'''
if __name__ == "__main__":

    sample_result = {
        "prediction": "DDoS",
        "uncertain": False,
        "anomaly": True,
    }

    response = generate_response(sample_result)

    print("\n========== RESPONSE ENGINE TEST ==========")

    for key, value in response.items():
        print(f"{key}: {value}")
        '''

# --------------------------------------------------
# QUICK TEST - ALL RESPONSE CONDITIONS
# --------------------------------------------------

if __name__ == "__main__":

    test_cases = [
        {
            "name": "Normal Traffic",
            "result": {
                "prediction": "Normal",
                "uncertain": False,
                "anomaly": False,
            },
        },
        {
            "name": "Flash Crowd Traffic",
            "result": {
                "prediction": "Flash_Crowd",
                "uncertain": False,
                "anomaly": False,
            },
        },
        {
            "name": "DDoS Attack",
            "result": {
                "prediction": "DDoS",
                "uncertain": False,
                "anomaly": True,
            },
        },
        {
            "name": "Uncertain Traffic",
            "result": {
                "prediction": "Flash_Crowd",
                "uncertain": True,
                "anomaly": False,
            },
        },
    ]

    for test in test_cases:
        print(f"\n========== {test['name']} ==========")

        response = generate_response(test["result"])

        for key, value in response.items():
            print(f"{key}: {value}")

