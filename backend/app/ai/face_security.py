import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort

from backend.app.core.config import settings

logger = logging.getLogger(__name__)

_MODEL_SPECS = (
    ("2.7_80x80_MiniFASNetV2.onnx", 2.7),
    ("4_0_0_80x80_MiniFASNetV1SE.onnx", 4.0),
)


class FaceSecurityGuard:
    """MiniFASNet inference using the upstream Silent-Face preprocessing."""

    def __init__(self) -> None:
        self._sessions: list[tuple[ort.InferenceSession, float]] = []
        self._load_error: str | None = None

    def _load_models(self) -> None:
        if self._sessions or self._load_error:
            return
        model_dir = Path(settings.PAD_MODEL_DIR)
        try:
            sessions = []
            for filename, scale in _MODEL_SPECS:
                model_path = model_dir / filename
                if not model_path.is_file():
                    raise FileNotFoundError(f"Thiếu model PAD: {model_path}")
                session = ort.InferenceSession(
                    str(model_path),
                    providers=["CoreMLExecutionProvider", "CPUExecutionProvider"],
                )
                input_meta = session.get_inputs()
                output_meta = session.get_outputs()
                if (
                    len(input_meta) != 1
                    or input_meta[0].name != "input"
                    or input_meta[0].shape != [1, 3, 80, 80]
                    or len(output_meta) != 1
                    or output_meta[0].name != "logits"
                    or output_meta[0].shape != [1, 3]
                ):
                    raise RuntimeError(f"Không đúng giao diện ONNX của {filename}.")
                sessions.append((session, scale))
            self._sessions = sessions
        except Exception as error:
            self._load_error = f"{type(error).__name__}: {error}"
            logger.exception("Không thể nạp đầy đủ các model PAD.")

    @staticmethod
    def _crop_at_scale(
        image: np.ndarray,
        bbox: list[int] | tuple[int, ...],
        scale: float,
    ) -> np.ndarray:
        height, width = image.shape[:2]
        x1, y1, x2, y2 = (float(value) for value in bbox[:4])
        box_width = max(1.0, x2 - x1)
        box_height = max(1.0, y2 - y1)
        actual_scale = min(
            (height - 1) / box_height,
            (width - 1) / box_width,
            scale,
        )
        crop_width = box_width * actual_scale
        crop_height = box_height * actual_scale
        center_x = x1 + box_width / 2
        center_y = y1 + box_height / 2
        left = center_x - crop_width / 2
        top = center_y - crop_height / 2
        right = center_x + crop_width / 2
        bottom = center_y + crop_height / 2

        if left < 0:
            right -= left
            left = 0
        if top < 0:
            bottom -= top
            top = 0
        if right > width - 1:
            left -= right - width + 1
            right = width - 1
        if bottom > height - 1:
            top -= bottom - height + 1
            bottom = height - 1

        x_start, y_start = max(0, int(left)), max(0, int(top))
        x_end, y_end = min(width, int(right) + 1), min(height, int(bottom) + 1)
        crop = image[y_start:y_end, x_start:x_end]
        if crop.size == 0:
            raise ValueError("Không thể cắt vùng khuôn mặt cho model PAD.")
        return cv2.resize(crop, (80, 80), interpolation=cv2.INTER_LINEAR)

    @staticmethod
    def _softmax(logits: np.ndarray) -> np.ndarray:
        shifted = logits - np.max(logits)
        exp_values = np.exp(shifted)
        return exp_values / np.sum(exp_values)

    def pad_status(self) -> dict[str, Any]:
        self._load_models()
        if self._load_error:
            return {
                "available": False,
                "model": "Silent-Face-Anti-Spoofing MiniFASNetV2 + MiniFASNetV1SE",
                "reason": self._load_error,
                "evaluation_status": "not_evaluated",
                "providers": [],
            }
        providers = sorted({
            provider
            for session, _ in self._sessions
            for provider in session.get_providers()
        })
        return {
            "available": True,
            "model": "Silent-Face-Anti-Spoofing MiniFASNetV2 + MiniFASNetV1SE",
            "reason": None,
            "evaluation_status": "not_evaluated",
            "providers": providers,
        }

    def check_single_face(self, detected_faces_count: int) -> dict[str, Any]:
        if detected_faces_count == 0:
            return {"valid": False, "reason": "Không phát hiện khuôn mặt nào trong khung hình"}
        if detected_faces_count > 1:
            return {
                "valid": False,
                "reason": f"Phát hiện {detected_faces_count} khuôn mặt. Chỉ được phép 1 người trước camera",
            }
        return {"valid": True, "reason": None}

    def check_frequency_liveness(self, face_crop: np.ndarray) -> dict[str, Any]:
        """Retained only for diagnostics; never used to authorize registration or attendance."""
        if face_crop is None or face_crop.size == 0:
            return {"is_live": False, "score": 0.0, "reason": "Ảnh khuôn mặt trống"}
        return {
            "is_live": False,
            "score": 0.0,
            "reason": "Phân tích Fourier không được dùng để xác minh PAD.",
        }

    def check_presentation_attack(
        self,
        image: np.ndarray,
        bbox: list[int] | tuple[int, ...] | None = None,
    ) -> dict[str, Any]:
        status = self.pad_status()
        if not status["available"]:
            return {**status, "is_live": False, "score": 0.0}
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            return {
                **status,
                "available": False,
                "is_live": False,
                "score": 0.0,
                "reason": "Không có ảnh hợp lệ để kiểm tra PAD.",
            }
        if bbox is None:
            bbox = [0, 0, image.shape[1], image.shape[0]]

        try:
            probabilities = np.zeros(3, dtype=np.float64)
            for session, scale in self._sessions:
                crop = self._crop_at_scale(image, bbox, scale)
                # Upstream ToTensor converts the OpenCV BGR array to CHW float32
                # without channel swapping or division by 255.
                tensor = np.ascontiguousarray(
                    crop.transpose(2, 0, 1)[None, ...],
                    dtype=np.float32,
                )
                logits = session.run(["logits"], {"input": tensor})[0][0]
                probabilities += self._softmax(logits)
            predicted_class = int(np.argmax(probabilities))
            live_score = float(probabilities[1] / len(self._sessions))
            return {
                **status,
                "is_live": predicted_class == 1,
                "score": round(live_score, 6),
                "probabilities": {
                    "spoof_class_0": round(float(probabilities[0] / len(self._sessions)), 6),
                    "live_class_1": round(live_score, 6),
                    "spoof_class_2": round(float(probabilities[2] / len(self._sessions)), 6),
                },
                "reason": None if predicted_class == 1 else "Model PAD phân loại đây là ảnh giả mạo.",
            }
        except Exception as error:
            logger.exception("Inference PAD thất bại.")
            self._sessions = []
            self._load_error = f"InferenceError: {type(error).__name__}: {error}"
            return {
                **self.pad_status(),
                "available": False,
                "is_live": False,
                "score": 0.0,
                "reason": "Không thể chạy inference PAD; hệ thống từ chối yêu cầu.",
            }


security_guard = FaceSecurityGuard()
