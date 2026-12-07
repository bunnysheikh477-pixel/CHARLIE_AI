
import cv2
import os

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")


class FaceDetector:

    def __init__(
        self,
        model_path=os.path.join(
            MODELS_DIR, "face_detection_yunet_2023mar.onnx"
        ),
    ):

        model_path = os.path.abspath(model_path)

        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Face detection model not found: {model_path}"
            )

        self.detector = cv2.FaceDetectorYN.create(
            model=model_path,
            config="",
            input_size=(320, 320),
            score_threshold=0.85,
            nms_threshold=0.3,
            top_k=5000
        )

    def detect_faces(self, frame):

        height, width = frame.shape[:2]

        self.detector.setInputSize((width, height))

        _, faces = self.detector.detect(frame)

        return faces if faces is not None else []

    def draw_faces(self, frame, faces):

        for face in faces:

            x, y, w, h = face[:4].astype(int)

            confidence = float(face[14])

            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )

            cv2.putText(
                frame,
                f"Face: {confidence:.2f}",
                (x, max(20, y - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

        return frame
