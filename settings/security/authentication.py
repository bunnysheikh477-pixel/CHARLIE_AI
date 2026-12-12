
import cv2
import sqlite3
import numpy as np
import os
import sys
import time

# Add the "settings" folder to the import path so the sibling
# packages ("visions", "security") can be imported no matter which
# directory this script is launched from.
SETTINGS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SETTINGS_DIR not in sys.path:
    sys.path.insert(0, SETTINGS_DIR)

from visions.face_detection import FaceDetector
from visions.face_recognition import FaceRecognizer
from visions.liveness_detection import LivenessDetector

SECURITY_DIR = os.path.dirname(os.path.abspath(__file__))


class AuthenticationSystem:

    def __init__(
        self,
        database_path=os.path.join(
            SECURITY_DIR, "database", "authentication.db"
        ),
        detection_model=None,
        recognition_model=None,
        threshold=0.363
    ):

        self.database_path = os.path.abspath(database_path)
        self.liveness = LivenessDetector()
        self.threshold = threshold

        os.makedirs(
            os.path.dirname(self.database_path),
            exist_ok=True
        )

        # When no model path is given, the classes fall back to their
        # own defaults, which already point at the correct files in
        # settings/visions/models regardless of the working directory.
        self.detector = (
            FaceDetector(detection_model)
            if detection_model
            else FaceDetector()
        )
        self.recognizer = (
            FaceRecognizer(recognition_model)
            if recognition_model
            else FaceRecognizer()
        )

        self.create_database()

    # ---------------------------------
    # DATABASE SETUP
    # ---------------------------------

    def create_database(self):

        with sqlite3.connect(self.database_path) as conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS authorized_users (
                    id INTEGER PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    embedding BLOB NOT NULL
                )
            """)

    # ---------------------------------
    # FACE CAPTURE
    # ---------------------------------

    def capture_embeddings(
        self,
        required_samples=5,
        auto_capture=True,
        auto_capture_interval=0.6,
    ):

        camera = cv2.VideoCapture(0)

        if not camera.isOpened():
            raise RuntimeError("Unable to access webcam")

        embeddings = []

        print("\nULTRON FACE CAPTURE STARTED")
        print(f"Capture {required_samples} samples.")
        if auto_capture:
            print(
                "Samples are captured automatically "
                "when exactly one face is visible."
            )
        else:
            print("Press SPACE to capture a sample.")
        print("Press Q to cancel.")

        # Let the camera settle before the first automatic capture so we
        # do not grab a dark or blurry first frame.
        last_capture_time = time.time()

        try:

            while len(embeddings) < required_samples:

                success, frame = camera.read()

                if not success:
                    print("Camera frame unavailable.")
                    break

                faces = self.detector.detect_faces(frame)

                display_frame = self.detector.draw_faces(
                    frame.copy(),
                    faces
                )

                message = (
                    f"Samples: {len(embeddings)}/{required_samples}"
                )

                cv2.putText(
                    display_frame,
                    message,
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )

                if auto_capture:
                    hint = (
                        "Auto-capturing: keep one face in view"
                        if len(faces) == 1
                        else "Looking for exactly one face..."
                    )
                else:
                    hint = "Press SPACE to capture, Q to cancel"

                cv2.putText(
                    display_frame,
                    hint,
                    (20, 65),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

                cv2.imshow(
                    "ULTRON Authentication",
                    display_frame
                )

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    return None

                now = time.time()

                should_capture = (
                    key == 32
                    or (
                        auto_capture
                        and len(faces) == 1
                        and (now - last_capture_time)
                        >= auto_capture_interval
                    )
                )

                if not should_capture:
                    continue

                if len(faces) != 1:
                    print(
                        "Please keep exactly one face "
                        "visible in the camera."
                    )
                    continue

                embedding = self.recognizer.extract_embedding(
                    frame,
                    faces[0]
                )

                embeddings.append(embedding)

                last_capture_time = time.time()

                print(
                    f"Sample {len(embeddings)} captured."
                )

            if len(embeddings) != required_samples:
                return None

            return embeddings

        finally:

            camera.release()
            cv2.destroyAllWindows()

    # ---------------------------------
    # NORMALIZE EMBEDDINGS
    # ---------------------------------

    @staticmethod
    def create_template(embeddings):

        vectors = np.vstack(embeddings).astype(np.float32)

        template = np.mean(vectors, axis=0)

        norm = np.linalg.norm(template)

        if norm == 0:
            raise ValueError("Invalid face embedding.")

        template = template / norm

        return template.astype(np.float32)

    # ---------------------------------
    # FACE REGISTRATION
    # ---------------------------------

    def register_face(self, username="owner"):

        with sqlite3.connect(self.database_path) as conn:

            existing = conn.execute(
                "SELECT id FROM authorized_users WHERE username = ?",
                (username,)
            ).fetchone()

        if existing:
            print("User already registered.")
            return False

        print("\nStarting face registration...")

        embeddings = self.capture_embeddings(5)

        if embeddings is None:
            print("Registration cancelled or incomplete.")
            return False

        template = self.create_template(embeddings)

        with sqlite3.connect(self.database_path) as conn:

            conn.execute(
                """
                INSERT INTO authorized_users
                (username, embedding)
                VALUES (?, ?)
                """,
                (
                    username,
                    template.tobytes()
                )
            )

        print("Face registered successfully!")
        return True

    # ---------------------------------
    # FACE AUTHENTICATION
    # ---------------------------------

    def has_registered_face(self, username="owner"):

        with sqlite3.connect(self.database_path) as conn:

            result = conn.execute(
                "SELECT id FROM authorized_users WHERE username = ?",
                (username,)
            ).fetchone()

        return result is not None

    def authenticate(self, username="owner"):

        with sqlite3.connect(self.database_path) as conn:

            result = conn.execute(
                """
                SELECT embedding
                FROM authorized_users
                WHERE username = ?
                """,
                (username,)
            ).fetchone()

        if result is None:
            print("No registered face found.")
            return False

        registered_embedding = np.frombuffer(
            result[0],
            dtype=np.float32
        ).copy().reshape(1, -1)

        print("\nULTRON FACE VERIFICATION")

        # ---------------------------------
        # LIVENESS VERIFICATION
        # ---------------------------------

        print("\nChecking whether user is live...")

        try:
            is_live = self.liveness.check_liveness()
        except RuntimeError as exc:
            print(f"Liveness check failed: {exc}")
            print("ULTRON ACCESS DENIED")
            return False

        if not is_live:
            print("Liveness verification failed.")
            print("ULTRON ACCESS DENIED")
            return False

        print("Liveness verified successfully.")

        # Let the OS release the webcam before we open it again.
        time.sleep(0.5)

        # ---------------------------------
        # FACE CAPTURE
        # ---------------------------------

        try:
            live_embeddings = self.capture_embeddings(3)
        except RuntimeError as exc:
            print(f"Face capture failed: {exc}")
            print("ULTRON ACCESS DENIED")
            return False

        if live_embeddings is None:
            print("Authentication cancelled.")
            return False

        # ---------------------------------
        # FACE COMPARISON
        # ---------------------------------

        successful_matches = 0
        scores = []

        for live_embedding in live_embeddings:

            score = self.recognizer.compare_faces(
                registered_embedding,
                live_embedding
            )

            scores.append(score)

            if score >= self.threshold:
                successful_matches += 1

        average_score = float(np.mean(scores))

        print(f"Average similarity: {average_score:.4f}")

        print(
            f"Successful matches: {successful_matches}/3"
        )

        # ---------------------------------
        # ACCESS CONTROL
        # ---------------------------------

        if successful_matches >= 2:

            print("FACE VERIFIED")
            print("ULTRON ACCESS GRANTED")

            return True

        print("FACE NOT RECOGNIZED")
        print("ULTRON ACCESS DENIED")

        return False

    # ---------------------------------
    # CLEANUP
    # ---------------------------------

    def close(self):

        try:
            self.liveness.close()
        except Exception:
            pass
