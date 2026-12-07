
import cv2
import numpy as np
import os

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")


class FaceRecognizer:

    def __init__(
        self,
        model_path=os.path.join(
            MODELS_DIR, "face_recognition_sface_2021dec.onnx"
        ),
    ):

        model_path = os.path.abspath(model_path)

        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Face recognition model not found: {model_path}"
            )

        self.recognizer = cv2.FaceRecognizerSF.create(
            model_path,
            ""
        )

    def extract_embedding(self, frame, face):

        aligned_face = self.recognizer.alignCrop(
            frame,
            face
        )

        embedding = self.recognizer.feature(
            aligned_face
        )

        return embedding

    def compare_faces(self, embedding1, embedding2):

        score = float(
            self.recognizer.match(
                embedding1,
                embedding2,
                cv2.FaceRecognizerSF_FR_COSINE
            )
        )

        return score

    def verify_face(
        self,
        registered_embedding,
        live_embedding,
        threshold=0.363
    ):

        score = self.compare_faces(
            registered_embedding,
            live_embedding
        )

        return {
            "verified": score >= threshold,
            "similarity": score
        }
