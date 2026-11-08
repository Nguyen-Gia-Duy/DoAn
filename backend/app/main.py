import os
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import logging

from backend.app.core.config import settings
from backend.app.core.database import (
    SessionLocal,
    check_face_challenge_schema,
    check_attendance_review_schema,
    check_attendance_schema,
    check_db_connection,
)
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.academic_routes import router as academic_router
from backend.app.routes.attendance_routes import router as attendance_router
from backend.app.routes.dashboard_routes import router as dashboard_router
from backend.app.routes.audit_routes import router as audit_router
from backend.app.routes.report_routes import router as report_router
from backend.app.routes.attendance_review_routes import router as attendance_review_router
from backend.app.routes.student_portal_routes import router as student_portal_router
from backend.app.ai.face_detector import detector
from backend.app.ai.face_embedding import embedding_extractor
from backend.app.ai.face_security import security_guard
from backend.app.services.attendance_service import attendance_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Khởi động FaceAttend Enterprise API Server...")
    is_connected = check_db_connection()
    if is_connected:
        logger.info("Kết nối MySQL 'faceattend' thành công.")
        schema_ready, missing = check_attendance_schema()
        if schema_ready:
            logger.info("Schema điểm danh đã sẵn sàng.")
        else:
            logger.error("Thiếu schema điểm danh: %s", ", ".join(missing))
    else:
        logger.warning("Cảnh báo: Chưa thể kết nối MySQL 'faceattend'. Vui lòng kiểm tra thông tin trong .env.")

    async def reconcile_expired_sessions() -> None:
        while True:
            if check_db_connection() and check_attendance_schema()[0]:
                try:
                    def reconcile() -> int:
                        with SessionLocal() as db:
                            return attendance_service.reconcile_expired_sessions(db)

                    await asyncio.to_thread(reconcile)
                except Exception:
                    logger.exception("Đối soát tự động phiên điểm danh thất bại.")
            await asyncio.sleep(max(1, settings.ATTENDANCE_RECONCILE_INTERVAL_SECONDS))

    reconciliation_task = asyncio.create_task(reconcile_expired_sessions())
    yield
    reconciliation_task.cancel()
    try:
        await reconciliation_task
    except asyncio.CancelledError:
        pass
    logger.info("Dừng FaceAttend Enterprise API Server.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Hệ thống Quản lý Sinh viên và Điểm danh Tự động bằng Nhận diện Khuôn mặt AI (Đồ án tốt nghiệp CNTT)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký các nhóm API Route dưới tiền tố /api
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(academic_router, prefix=settings.API_V1_STR)
app.include_router(attendance_router, prefix=settings.API_V1_STR)
app.include_router(dashboard_router, prefix=settings.API_V1_STR)
app.include_router(audit_router, prefix=settings.API_V1_STR)
app.include_router(report_router, prefix=settings.API_V1_STR)
app.include_router(attendance_review_router, prefix=settings.API_V1_STR)
app.include_router(student_portal_router, prefix=settings.API_V1_STR)

@app.get("/api/openapi.json", include_in_schema=False)
def legacy_openapi_schema():
    return app.openapi()

@app.get("/api/health", tags=["Hệ thống"])
def health_check():
    db_ok = check_db_connection()
    ai_ok = (detector is not None) and (embedding_extractor is not None)
    attendance_schema_ok, missing = check_attendance_schema() if db_ok else (False, [])
    review_schema_ok, review_missing = (
        check_attendance_review_schema() if db_ok else (False, [])
    )
    challenge_schema_ok, challenge_missing = (
        check_face_challenge_schema() if db_ok else (False, [])
    )
    pad_status = security_guard.pad_status()
    pad_ok = pad_status["available"] and challenge_schema_ok
    return {
        "status": "healthy" if (
            db_ok and ai_ok and attendance_schema_ok and review_schema_ok
            and challenge_schema_ok and pad_status["available"]
        ) else "degraded",
        "app": settings.PROJECT_NAME,
        "database": "connected" if db_ok else "error",
        "attendance_schema": "ready" if attendance_schema_ok else "missing",
        "attendance_schema_missing": missing,
        "attendance_reviews": "ready" if review_schema_ok else "not_ready",
        "attendance_reviews_missing": review_missing,
        "ai_model": "ready" if ai_ok else "not_ready",
        "presentation_attack_detection": "ready" if pad_status["available"] else "not_configured",
        "pad_model": pad_status,
        "face_challenge": "ready" if challenge_schema_ok else "not_ready",
        "face_challenge_schema_missing": challenge_missing,
        "version": "1.0.0"
    }

# Phục vụ Single Page Application (SPA) React từ thư mục `dist` trên cổng 8000
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST_DIR = PROJECT_ROOT / "dist"
ASSETS_DIR = FRONTEND_DIST_DIR / "assets"

if os.path.exists(ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")

@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa_frontend(request: Request, full_path: str):
    """
    SPA Fallback: Bất kỳ URL nào không bắt đầu bằng /api hoặc /docs sẽ trả về index.html của React.
    Đảm bảo React Router hoạt động mượt mà khi refresh trang trên cổng 8000.
    """
    if full_path.startswith(("api", "docs", "redoc")):
        return JSONResponse(status_code=404, content={"detail": "API endpoint not found"})

    if Path(full_path).suffix:
        raise HTTPException(status_code=404, detail="Frontend asset not found")

    index_html = FRONTEND_DIST_DIR / "index.html"
    if os.path.exists(index_html):
        return FileResponse(index_html)
    return JSONResponse(
        status_code=200,
        content={
            "message": "FaceAttend Enterprise API Server đang chạy trên cổng 8000.",
            "docs": "/docs",
            "frontend_status": "Vui lòng chạy 'npm run build' để tạo thư mục dist/ nếu muốn phục vụ giao diện React qua cổng này."
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
