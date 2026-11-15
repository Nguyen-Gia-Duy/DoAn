import React, { useRef, useState, useEffect } from 'react';
import { Camera, RefreshCw, CheckCircle, AlertCircle } from 'lucide-react';
import api from '../services/api';

interface WebcamCaptureProps {
  onCapture: (imageBase64: string) => void;
  onCameraError?: (message: string) => void;
  actionButtonText?: string;
  isProcessing?: boolean;
  challengeAction?: string;
  autoCapture?: boolean;
}

export const WebcamCapture: React.FC<WebcamCaptureProps> = ({
  onCapture,
  onCameraError,
  actionButtonText = 'Chụp ảnh & Điểm danh',
  isProcessing = false,
  challengeAction,
  autoCapture = false,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [capturedImage, setCapturedImage] = useState<string | null>(null);
  const [isFaceAligned, setIsFaceAligned] = useState<boolean>(true);
  const [liveFeedback, setLiveFeedback] = useState('Đang chờ khung hình đạt yêu cầu.');
  const analysisInProgress = useRef(false);
  const stableFrames = useRef(0);
  const captureSent = useRef(false);
  const onCaptureRef = useRef(onCapture);
  const onCameraErrorRef = useRef(onCameraError);
  const mountedRef = useRef(false);
  const cameraRequestRef = useRef(0);

  useEffect(() => {
    onCaptureRef.current = onCapture;
  }, [onCapture]);

  useEffect(() => {
    onCameraErrorRef.current = onCameraError;
  }, [onCameraError]);

  // Khởi động Camera thiết bị
  const startCamera = async () => {
    const requestId = ++cameraRequestRef.current;
    try {
      setCameraError(null);
      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 640 },
          height: { ideal: 480 },
          facingMode: 'user',
        },
        audio: false,
      });
      if (!mountedRef.current || requestId !== cameraRequestRef.current) {
        mediaStream.getTracks().forEach((track) => track.stop());
        return;
      }
      streamRef.current = mediaStream;
      setStream(mediaStream);
      if (videoRef.current) {
        videoRef.current.srcObject = mediaStream;
      }
    } catch (err: any) {
      console.error('Camera access error:', err);
      if (mountedRef.current && requestId === cameraRequestRef.current) {
        const message =
          'Không thể mở webcam hoặc quyền truy cập camera bị từ chối. Challenge yêu cầu camera; ảnh tải lên không được chấp nhận.';
        setCameraError(message);
        onCameraErrorRef.current?.(message);
      }
    }
  };

  useEffect(() => {
    mountedRef.current = true;
    void startCamera();
    return () => {
      mountedRef.current = false;
      cameraRequestRef.current += 1;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    };
  }, []);

  useEffect(() => {
    setCapturedImage(null);
  }, [challengeAction]);

  useEffect(() => {
    stableFrames.current = 0;
    captureSent.current = false;
    setLiveFeedback('Đang kiểm tra khuôn mặt, chất lượng ảnh và PAD.');
  }, [challengeAction, autoCapture]);

  useEffect(() => {
    if (!autoCapture || !challengeAction || isProcessing || cameraError) return;

    let active = true;
    const analyzeFrame = async () => {
      if (
        !active ||
        analysisInProgress.current ||
        captureSent.current ||
        !videoRef.current ||
        videoRef.current.readyState !== 4
      ) return;
      const frame = getCurrentFrame();
      if (!frame) return;

      analysisInProgress.current = true;
      try {
        const { data } = await api.post('/face-profiles/verify-pose', {
          image_base64: frame,
        });
        if (!active) return;
        const feedback = data.feedback || 'Đang xác minh khuôn mặt...';
        if (
          !data.face_detected
          || data.pose_type === 'MULTIPLE'
          || !data.is_clear
          || !data.is_bright
        ) {
          setLiveFeedback(`Chất lượng khung hình: ${feedback}`);
        } else if (!data.pad_available) {
          setLiveFeedback(`PAD chưa khả dụng: ${feedback}`);
        } else if (!data.is_live) {
          setLiveFeedback(`PAD không xác nhận khuôn mặt trực tiếp: ${feedback}`);
        } else {
          setLiveFeedback(feedback);
        }
        const frameIsValid = data.face_detected
          && data.pose_type === challengeAction
          && data.is_clear
          && data.is_bright
          && data.pad_available
          && data.is_live;
        stableFrames.current = frameIsValid ? stableFrames.current + 1 : 0;
        if (stableFrames.current >= 2 && !captureSent.current) {
          captureSent.current = true;
          setLiveFeedback('Đã xác minh PAD và chất lượng. Đang gửi khung hình.');
          streamRef.current?.getTracks().forEach((track) => track.stop());
          streamRef.current = null;
          setStream(null);
          onCaptureRef.current(frame);
        }
      } catch (error) {
        if (!active) return;
        const detail = (
          error as { response?: { data?: { detail?: unknown } } }
        ).response?.data?.detail;
        setLiveFeedback(
          typeof detail === 'string'
            ? `Lỗi xác minh từ máy chủ: ${detail}`
            : 'Không thể xác minh khung hình với máy chủ.'
        );
      } finally {
        analysisInProgress.current = false;
      }
    };

    const intervalId = window.setInterval(() => void analyzeFrame(), 1600);
    void analyzeFrame();
    return () => {
      active = false;
      window.clearInterval(intervalId);
    };
  }, [autoCapture, challengeAction, isProcessing, cameraError]);

  const getCurrentFrame = () => {
    if (!videoRef.current || !canvasRef.current) return null;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;

    const ctx = canvas.getContext('2d');
    if (!ctx) return null;

    // Flip canvas horizontally to match mirror preview
    ctx.translate(canvas.width, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    return canvas.toDataURL('image/jpeg', 0.92);
  };

  // Chụp ảnh từ khung hình video hiện tại
  const captureFrame = () => {
    const base64 = getCurrentFrame();
    if (base64) setCapturedImage(base64);
  };

  const retakePhoto = () => {
    setCapturedImage(null);
    if (!stream) {
      startCamera();
    }
  };

  const handleConfirm = () => {
    if (capturedImage) {
      onCapture(capturedImage);
    }
  };

  return (
    <div className="flex flex-col items-center w-full max-w-lg mx-auto">
      {/* Khung hiển thị Video / Canvas */}
      <div className="relative w-full aspect-4/3 bg-slate-900 rounded-3xl overflow-hidden border-2 border-slate-700 shadow-xl flex items-center justify-center">
        {capturedImage ? (
          // Khung ảnh đã chụp
          <img
            src={capturedImage}
            alt="Captured face"
            className="w-full h-full object-cover"
          />
        ) : (
          // Live Webcam Stream
          <>
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="w-full h-full object-cover transform -scale-x-100"
            />

            {/* Face Oval Positioning Guide */}
            <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
              <div className="w-56 h-72 border-2 border-dashed border-sky-400/80 rounded-[50%] flex items-center justify-center shadow-[0_0_20px_rgba(56,189,248,0.2)]">
                {/* Scanning Laser Line */}
                <div className="w-full h-0.5 bg-gradient-to-r from-transparent via-cyan-400 to-transparent animate-pulse" />
              </div>
            </div>

            {/* HUD Status Bar */}
            <div className="absolute top-4 left-4 right-4 flex items-center justify-between text-xs text-white bg-slate-900/60 backdrop-blur-md px-3.5 py-2 rounded-xl">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping" />
                <span className="font-medium text-emerald-400">CAMERA ĐANG BẬT</span>
              </div>
            </div>

            <div className="absolute bottom-4 inset-x-4 text-center">
              <span className="inline-block bg-slate-900/75 backdrop-blur-md text-slate-200 text-xs px-3.5 py-1.5 rounded-full font-medium shadow-md">
                {challengeAction
                  ? `Challenge máy chủ: ${challengeAction === 'FRONTAL' ? 'nhìn thẳng' : challengeAction === 'LEFT' ? 'quay trái' : 'quay phải'}`
                  : 'Căn chỉnh khuôn mặt vào khung elip'}
              </span>
              {autoCapture && (
                <span role="status" className="mt-2 inline-block bg-slate-900/75 px-3.5 py-1.5 text-xs text-white rounded-full">
                  {liveFeedback}
                </span>
              )}
            </div>
          </>
        )}

        <canvas ref={canvasRef} className="hidden" />

        {/* Lỗi Camera */}
        {cameraError && !capturedImage && (
          <div className="absolute inset-0 bg-slate-900/90 p-6 flex flex-col items-center justify-center text-center text-white">
            <AlertCircle className="w-12 h-12 text-amber-400 mb-3" />
            <p className="text-sm text-slate-300 mb-4">{cameraError}</p>
          </div>
        )}
      </div>

      {/* Điều khiển Action Buttons */}
      <div className="mt-5 w-full flex items-center justify-center gap-3">
        {autoCapture ? (
          <p role="status" className="text-center text-sm text-slate-600 dark:text-slate-300">
            {isProcessing ? 'Đang gửi khung hình đã xác minh...' : liveFeedback}
          </p>
        ) : capturedImage ? (
          <>
            <button
              onClick={retakePhoto}
              disabled={isProcessing}
              className="px-5 py-2.5 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl text-sm font-semibold flex items-center gap-2 transition-colors disabled:opacity-50"
            >
              <RefreshCw className="w-4 h-4" />
              Chụp lại
            </button>
            <button
              onClick={handleConfirm}
              disabled={isProcessing}
              className="flex-1 max-w-xs px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-sm font-bold flex items-center justify-center gap-2 shadow-lg shadow-blue-500/20 transition-all disabled:opacity-50"
            >
              {isProcessing ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Đang xử lý AI...
                </>
              ) : (
                <>
                  <CheckCircle className="w-4 h-4" />
                  Xác nhận khuôn mặt
                </>
              )}
            </button>
          </>
        ) : (
          <button
            onClick={captureFrame}
            disabled={!!cameraError || isProcessing}
            className="w-full max-w-sm px-6 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-xl text-sm font-bold flex items-center justify-center gap-2 shadow-lg shadow-blue-500/30 transition-all disabled:opacity-50"
          >
            <Camera className="w-5 h-5" />
            {actionButtonText}
          </button>
        )}
      </div>
    </div>
  );
};

export default WebcamCapture;
