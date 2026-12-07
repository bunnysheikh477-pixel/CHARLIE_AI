
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import random
import time
import math
import os

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
DEFAULT_MODEL = os.path.join(MODELS_DIR, "face_landmarker.task")


class LivenessDetector:

    def __init__(self, model_path=DEFAULT_MODEL):

        model_path = os.path.abspath(model_path)

        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Face landmarker model not found: {model_path}"
            )

        base_options = mp_python.BaseOptions(
            model_asset_path=model_path
        )

        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.6,
            min_face_presence_confidence=0.6,
            min_tracking_confidence=0.6
        )

        self.face_landmarker = vision.FaceLandmarker.create_from_options(
            options
        )

        self.challenges = [
            "BLINK",
            "TURN LEFT",
            "TURN RIGHT"
        ]

    # --------------------------------
    # EYE ASPECT RATIO
    # --------------------------------

    def eye_aspect_ratio(self, landmarks, indices, width, height):

        points = []

        for index in indices:

            landmark = landmarks[index]

            points.append((
                int(landmark.x * width),
                int(landmark.y * height)
            ))

        vertical_1 = math.dist(points[1], points[5])
        vertical_2 = math.dist(points[2], points[4])
        horizontal = math.dist(points[0], points[3])

        if horizontal == 0:
            return 0

        return (
            vertical_1 + vertical_2
        ) / (2.0 * horizontal)

    # --------------------------------
    # HEAD TURN OFFSET
    # --------------------------------

    @staticmethod
    def _head_turn_offset(landmarks):

        nose = landmarks[1]
        left_eye = landmarks[33]
        right_eye = landmarks[263]

        eye_center = (
            left_eye.x + right_eye.x
        ) / 2

        return nose.x - eye_center

    # --------------------------------
    # RANDOM CHALLENGE
    # --------------------------------

    def generate_challenge(self):

        return random.choice(self.challenges)

    # --------------------------------
    # CHALLENGE VERIFICATION
    # --------------------------------

    def verify_challenge(self, frame, challenge):

        height, width = frame.shape[:2]

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_frame
        )

        results = self.face_landmarker.detect(mp_image)

        if not results.face_landmarks:
            return False

        landmarks = results.face_landmarks[0]

        if challenge == "BLINK":

            left_eye = [362, 385, 387, 263, 373, 380]

            right_eye = [33, 160, 158, 133, 153, 144]

            left_ear = self.eye_aspect_ratio(
                landmarks, left_eye, width, height
            )

            right_ear = self.eye_aspect_ratio(
                landmarks, right_eye, width, height
            )

            average_ear = (left_ear + right_ear) / 2

            return average_ear < 0.20

        elif challenge == "TURN LEFT":

            offset = self._head_turn_offset(landmarks)

            # In the raw (non-mirrored) camera image, x increases
            # toward the subject's LEFT. A positive offset means the
            # nose moved left relative to the eyes.
            return offset > 0.035

        elif challenge == "TURN RIGHT":

            offset = self._head_turn_offset(landmarks)

            # Negative offset means the nose moved to the subject's
            # right relative to the eyes.
            return offset < -0.035

        return False

    # --------------------------------
    # LIVE VERIFICATION
    # --------------------------------

    def check_liveness(self, camera_index=0, timeout=25):

        camera = cv2.VideoCapture(camera_index)

        if not camera.isOpened():
            raise RuntimeError("Webcam unavailable")

        challenge = self.generate_challenge()

        start_time = time.time()

        verified = False

        print("\nULTRON LIVENESS CHECK")
        print("Your challenge:", challenge)

        try:

            while time.time() - start_time < timeout:

                success, frame = camera.read()

                if not success:
                    break

                verified = self.verify_challenge(
                    frame,
                    challenge
                )

                cv2.putText(
                    frame,
                    f"Challenge: {challenge}",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2
                )

                cv2.putText(
                    frame,
                    "Perform the requested action",
                    (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

                cv2.imshow(
                    "ULTRON Liveness Detection",
                    frame
                )

                if verified:
                    print("Liveness challenge passed!")
                    break

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            if not verified:
                print("Liveness verification failed.")

            return verified

        finally:

            camera.release()
            cv2.destroyAllWindows()

    # --------------------------------
    # CLEANUP
    # --------------------------------

    def close(self):

        self.face_landmarker.close()
