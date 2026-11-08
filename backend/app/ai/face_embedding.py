import logging
import numpy as np
from fastapi import HTTPException

logger = logging.getLogger(__name__)

class FaceEmbeddingExtractor:
    """Trích xuất và chuẩn hóa L2 vector đặc trưng 512 chiều từ khuôn mặt"""

    def normalize_embedding(self, embedding: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(embedding)
        if norm == 0:
            return embedding
        return embedding / norm

    def extract_from_raw_face(self, raw_face) -> np.ndarray:
        if raw_face is not None and hasattr(raw_face, 'embedding') and raw_face.embedding is not None:
            emb = np.array(raw_face.embedding, dtype=np.float32)
            return self.normalize_embedding(emb)
        raise HTTPException(
            status_code=503,
            detail="InsightFace/ONNX embedding model is unavailable. Face recognition is temporarily disabled.",
        )

embedding_extractor = FaceEmbeddingExtractor()
