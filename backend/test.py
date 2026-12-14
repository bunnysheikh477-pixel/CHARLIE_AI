
from backend.settings.visions.liveness_detection import LivenessDetector


def main():

    detector = LivenessDetector()

    result = detector.check_liveness()

    if result:
        print("\nULTRON: LIVE USER VERIFIED")
    else:
        print("\nULTRON: LIVENESS CHECK FAILED")


if __name__ == "__main__":
    main()
