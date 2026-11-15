import React, { useState, useRef, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import {
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Info,
  Sparkles,
  RefreshCw,
  Lock,
  Camera,
  Compass,
  ArrowRight,
  Trash2,
  Check,
} from 'lucide-react';

type PoseStep = 'FRONTAL' | 'LEFT' | 'RIGHT' | 'COMPLETED';
type ChallengePose = Exclude<PoseStep, 'COMPLETED'>;

export const FaceRegistrationPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isUpdateMode = searchParams.get('mode') === 'update';
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [cameraError, setCameraError] = useState<string | null>(null);
  const [padReady, setPadReady] = useState(false);
  const [padStatusChecked, setPadStatusChecked] = useState(false);
  const [padReadinessMessage, setPadReadinessMessage] = useState('');
  const [padEvaluationStatus, setPadEvaluationStatus] = useState('not_evaluated');
  const [challengeId, setChallengeId] = useState<string | null>(null);
  const [challengeActions, setChallengeActions] = useState<ChallengePose[]>([]);
  const [challengeIndex, setChallengeIndex] = useState(0);
  const [currentStep, setCurrentStep] = useState<PoseStep>('FRONTAL');
  const [autoCaptureEnabled, setAutoCaptureEnabled] = useState<boolean>(true);

  // Lưu trữ 3 ảnh theo 3 góc độ
  const [frontalImage, setFrontalImage] = useState<string | null>(null);
  const [leftImage, setLeftImage] = useState<string | null>(null);
  const [rightImage, setRightImage] = useState<string | null>(null);

  // Trạng thái phân tích live
  const [liveFeedback, setLiveFeedback] = useState<string>('Vui lòng nhìn thẳng vào khung elip');
  const [stabilityCounter, setStabilityCounter] = useState<number>(0);
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [consentGiven, setConsentGiven] = useState<boolean>(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [registeredProfile, setRegisteredProfile] = useState<any>(null);
  const [registrationError, setRegistrationError] = useState<string | null>(null);
  const analysisInProgress = useRef(false);

  useEffect(() => {
    let isActive = true;
    api.get('/health')
      .then(({ data }) => {
        if (!isActive) return;
        const modelReady = data.pad_model?.available === true;
        const challengeReady = data.face_challenge === 'ready';
        const ready = modelReady && challengeReady;
        setPadReady(ready);
        if (!modelReady) {
          setPadReadinessMessage(
            `Model PAD chưa sẵn sàng: ${data.pad_model?.reason || 'không có trạng thái khả dụng từ máy chủ.'}`
          );
        } else if (!challengeReady) {
          setPadReadinessMessage(
            `Model PAD đã nạp; schema challenge chưa sẵn sàng: ${(data.face_challenge_schema_missing || []).join(', ') || 'máy chủ chưa xác nhận bảng challenge'}.`
          );
        } else {
          setPadReadinessMessage('');
        }
        setPadEvaluationStatus(data.pad_model?.evaluation_status || 'not_evaluated');
        if (ready) {
          api.post('/face-profiles/challenge', {
            purpose: isUpdateMode ? 'UPDATE' : 'REGISTRATION',
          })
            .then(({ data: challenge }) => {
              if (!isActive) return;
              setChallengeId(challenge.challenge_id);
              setChallengeActions(challenge.actions);
              setChallengeIndex(0);
              setCurrentStep(challenge.actions[0]);
            })
            .catch((error: any) => {
              if (!isActive) return;
              setPadReady(false);
              setRegistrationError(
                error.response?.data?.detail || 'Không thể khởi tạo challenge PAD.'
              );
            });
        }
      })
      .catch(() => {
        if (isActive) {
          setPadReady(false);
          setPadReadinessMessage('Không thể kiểm tra trạng thái PAD và challenge từ máy chủ.');
        }
      })
      .finally(() => {
        if (isActive) setPadStatusChecked(true);
      });

    return () => {
      isActive = false;
    };
  }, [isUpdateMode]);

  // Khởi động Camera
  useEffect(() => {
    if (!padReady) return;
    let isActive = true;
    let mediaStream: MediaStream | null = null;
    const startCamera = async () => {
      try {
        setCameraError(null);
        mediaStream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
          audio: false,
        });
        if (!isActive) {
          mediaStream.getTracks().forEach((track) => track.stop());
          return;
        }
        if (videoRef.current) {
          videoRef.current.srcObject = mediaStream;
        }
      } catch (err) {
        if (isActive) setCameraError('Không thể mở camera thiết bị. Vui lòng cấp quyền truy cập webcam.');
      }
    };
    startCamera();

    return () => {
      isActive = false;
      mediaStream?.getTracks().forEach((track) => track.stop());
    };
  }, [padReady]);

  // Lấy frame hiện tại từ video
  const grabCurrentFrame = (): string | null => {
    if (!videoRef.current || !canvasRef.current) return null;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;

    ctx.translate(canvas.width, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.9);
  };

  const analyzeAndCapturePose = async (step: PoseStep, frameBase64: string) => {
    if (analysisInProgress.current) return;
    analysisInProgress.current = true;
    try {
      const response = await api.post('/face-profiles/verify-pose', { image_base64: frameBase64 });
      const pose = response.data;
      setLiveFeedback(pose.feedback || 'Đang phân tích khuôn mặt...');
      const validPose = pose.face_detected
        && pose.is_clear
        && pose.is_bright
        && pose.pad_available
        && pose.is_live
        && pose.pose_type === step;
      setStabilityCounter(validPose ? 4 : 0);
      if (validPose) triggerPoseCapture(step, frameBase64);
    } catch (requestError: any) {
      setRegistrationError(requestError.response?.data?.detail || 'Không thể phân tích tư thế khuôn mặt từ máy chủ.');
    } finally {
      analysisInProgress.current = false;
    }
  };

  // Auto-capture is driven by the backend's face pose and image-quality analysis.
  useEffect(() => {
    if (!padReady || !autoCaptureEnabled || currentStep === 'COMPLETED') return;

    const interval = setInterval(() => {
      if (!videoRef.current || videoRef.current.readyState !== 4) return;
      const frame = grabCurrentFrame();
      if (frame) void analyzeAndCapturePose(currentStep, frame);
    }, 1500);

    return () => clearInterval(interval);
  }, [currentStep, autoCaptureEnabled, padReady]);

  const triggerPoseCapture = (step: PoseStep, frameBase64: string) => {
    if (step === 'FRONTAL') {
      setFrontalImage(frameBase64);
      setLiveFeedback('Đã ghi nhận góc trực diện theo challenge.');
      setStabilityCounter(0);
    } else if (step === 'LEFT') {
      setLeftImage(frameBase64);
      setLiveFeedback('Đã ghi nhận góc trái theo challenge.');
      setStabilityCounter(0);
    } else if (step === 'RIGHT') {
      setRightImage(frameBase64);
      setStabilityCounter(0);
    }
    const nextIndex = challengeIndex + 1;
    setChallengeIndex(nextIndex);
    if (nextIndex >= challengeActions.length) {
      setCurrentStep('COMPLETED');
      setLiveFeedback('Đã hoàn tất challenge ba tư thế. Sẵn sàng gửi máy chủ xác minh.');
    } else {
      setCurrentStep(challengeActions[nextIndex]);
    }
  };

  const handleManualCapture = () => {
    const frame = grabCurrentFrame();
    if (frame) {
      void analyzeAndCapturePose(currentStep, frame);
    }
  };

  // Gửi toàn bộ 3 góc lên backend để trích xuất & mã hóa lưu database
  const handleSubmitRegistration = async () => {
    if (!frontalImage || !leftImage || !rightImage || !challengeId || challengeIndex !== 3) {
      setRegistrationError('Hoàn tất challenge PAD ba tư thế trước khi gửi đăng ký.');
      return;
    }
    if (!padReady) {
      setRegistrationError('Chưa thể đăng ký vì hệ thống chưa sẵn sàng kiểm tra chống giả mạo.');
      return;
    }
    if (!consentGiven) {
      setRegistrationError('Bạn cần đồng ý với mục đích và cách xử lý dữ liệu sinh trắc học.');
      return;
    }
    if (isUpdateMode && !currentPassword) {
      setRegistrationError('Nhập mật khẩu hiện tại để xác thực danh tính trước khi cập nhật.');
      return;
    }

    setIsProcessing(true);
    setRegistrationError(null);
    try {
      const imagesByPose = { FRONTAL: frontalImage, LEFT: leftImage, RIGHT: rightImage };
      const res = await api.post(
        isUpdateMode ? '/face-profiles/update' : '/face-profiles/register',
        {
          challenge_id: challengeId,
          challenge_frames: challengeActions.map((action) => imagesByPose[action]),
          consent_biometric: true,
          ...(isUpdateMode ? { current_password: currentPassword } : {}),
        }
      );

      setRegisteredProfile(res.data);
      setCurrentPassword('');
    } catch (err: any) {
      setRegistrationError(err.response?.data?.detail || 'Không thể lưu hồ sơ khuôn mặt. Vui lòng thử lại.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleReset = () => {
    setFrontalImage(null);
    setLeftImage(null);
    setRightImage(null);
    setCurrentStep('FRONTAL');
    setRegisteredProfile(null);
    setRegistrationError(null);
    setStabilityCounter(0);
    setChallengeId(null);
    setChallengeActions([]);
    setChallengeIndex(0);
    api.post('/face-profiles/challenge', {
      purpose: isUpdateMode ? 'UPDATE' : 'REGISTRATION',
    })
      .then(({ data: challenge }) => {
        setChallengeId(challenge.challenge_id);
        setChallengeActions(challenge.actions);
        setCurrentStep(challenge.actions[0]);
      })
      .catch((error: any) => {
        setPadReady(false);
        setRegistrationError(error.response?.data?.detail || 'Không thể tạo challenge PAD mới.');
      });
  };

  const handleRevoke = async () => {
    if (!confirm('Bạn có chắc chắn muốn thu hồi sự đồng ý và hủy kích hoạt mẫu sinh trắc học khuôn mặt?')) return;
    try {
      await api.delete('/face-profiles/revoke');
      navigate('/account');
    } catch (err: any) {
      setRegistrationError(err.response?.data?.detail || 'Không thể thu hồi hồ sơ khuôn mặt.');
    }
  };

  return (
    <div className="p-6 lg:p-8 max-w-5xl mx-auto space-y-6">
      {/* Title */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2">
            <ShieldCheck className="w-7 h-7 text-blue-600" />
            {isUpdateMode ? 'CẬP NHẬT KHUÔN MẶT ĐA GÓC' : 'ĐĂNG KÝ KHUÔN MẶT ĐA GÓC TỰ ĐỘNG'}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Hệ thống yêu cầu ba tư thế theo thứ tự ngẫu nhiên do máy chủ cấp. {isUpdateMode ? 'Cập nhật cần mật khẩu hiện tại, sự đồng ý và xác minh PAD; hồ sơ cũ chỉ được thay sau khi toàn bộ kiểm tra thành công.' : 'Mẫu khuôn mặt chỉ được lưu sau khi máy chủ xác minh đủ các bước bảo mật.'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-xs font-semibold flex items-center gap-2 bg-slate-100 dark:bg-slate-800 px-3 py-1.5 rounded-xl cursor-pointer">
            <input
              type="checkbox"
              checked={autoCaptureEnabled}
              onChange={(e) => setAutoCaptureEnabled(e.target.checked)}
              className="w-3.5 h-3.5 rounded text-blue-600"
            />
            <span>Tự động chụp khi chuẩn góc</span>
          </label>
        </div>
      </div>

      {padStatusChecked && !padReady && (
        <p role="status" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          Đăng ký đang tạm khóa: {padReadinessMessage} Hệ thống không chấp nhận ảnh thay thế.
        </p>
      )}
      {padReady && padEvaluationStatus !== 'evaluated' && (
        <p role="status" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          Model PAD đã nạp và chạy được, nhưng chưa được đánh giá thực nghiệm trên camera/ảnh của môi trường này.
        </p>
      )}

      {registrationError && <p role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{registrationError}</p>}

      <div className="grid grid-cols-3 gap-3">
        {challengeActions.map((action, index) => {
          const image = {
            FRONTAL: frontalImage,
            LEFT: leftImage,
            RIGHT: rightImage,
          }[action];
          const poseLabel = action === 'FRONTAL'
            ? 'Nhìn thẳng'
            : action === 'LEFT' ? 'Quay trái' : 'Quay phải';
          const isCurrent = currentStep === action;
          return (
            <div
              key={action}
              className={`flex items-center gap-3 rounded-2xl border p-3.5 transition-all ${
                image
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200'
                  : isCurrent
                    ? 'border-blue-400 bg-blue-50 text-blue-800 ring-2 ring-blue-500/20 dark:border-blue-700 dark:bg-blue-950/40 dark:text-blue-200'
                    : 'border-slate-200 bg-white text-slate-400 dark:border-slate-800 dark:bg-slate-900'
              }`}
            >
              <div className={`flex h-8 w-8 items-center justify-center rounded-xl text-xs font-bold ${
                image
                  ? 'bg-emerald-600 text-white'
                  : isCurrent
                    ? 'animate-pulse bg-blue-600 text-white'
                    : 'bg-slate-100 text-slate-500 dark:bg-slate-800'
              }`}>
                {image ? <Check className="h-4 w-4" /> : index + 1}
              </div>
              <div>
                <div className="text-xs font-bold">{index + 1}. {poseLabel}</div>
                <div className="text-[10px] opacity-80">Thứ tự challenge từ máy chủ</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Main Studio Viewport */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Camera Feed & Guide */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col items-center">
          <div className="relative w-full aspect-4/3 bg-slate-900 rounded-3xl overflow-hidden border-2 border-slate-700 shadow-xl flex items-center justify-center">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="w-full h-full object-cover transform -scale-x-100"
            />

            {/* Dynamic Facial Guide Overlay */}
            <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
              <div
                className={`w-56 h-72 border-2 border-dashed rounded-[50%] flex items-center justify-center transition-all ${
                  stabilityCounter >= 3
                    ? 'border-emerald-400 shadow-[0_0_25px_rgba(16,185,129,0.4)]'
                    : 'border-sky-400/80 shadow-[0_0_20px_rgba(56,189,248,0.2)]'
                }`}
              >
                {/* Visual arrow indicator for turning left/right */}
                {currentStep === 'LEFT' && (
                  <div className="text-cyan-300 font-extrabold text-sm flex items-center gap-1 bg-slate-900/80 px-3 py-1.5 rounded-full animate-bounce">
                    ⟵ Quay mặt sang trái
                  </div>
                )}
                {currentStep === 'RIGHT' && (
                  <div className="text-cyan-300 font-extrabold text-sm flex items-center gap-1 bg-slate-900/80 px-3 py-1.5 rounded-full animate-bounce">
                    Quay mặt sang phải ⟶
                  </div>
                )}
                {currentStep === 'FRONTAL' && (
                  <div className="w-full h-0.5 bg-gradient-to-r from-transparent via-cyan-400 to-transparent animate-pulse" />
                )}
              </div>
            </div>

            {/* Status Header Overlay */}
            <div className="absolute top-4 inset-x-4 flex items-center justify-between text-xs text-white bg-slate-900/70 backdrop-blur-md px-4 py-2 rounded-xl">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping" />
                <span className="font-bold text-emerald-400">
                  {currentStep === 'FRONTAL'
                    ? 'BƯỚC 1: TRỰC DIỆN'
                    : currentStep === 'LEFT'
                    ? 'BƯỚC 2: QUAY TRÁI'
                    : currentStep === 'RIGHT'
                    ? 'BƯỚC 3: QUAY PHẢI'
                    : 'HOÀN TẤT 3 GÓC'}
                </span>
              </div>
              <span className="text-amber-300 text-[11px]">Đăng ký hồ sơ khuôn mặt</span>
            </div>

            {/* Live Feedback Banner */}
            <div className="absolute bottom-4 inset-x-4 text-center">
              <span className="inline-block bg-slate-900/80 backdrop-blur-md text-slate-100 text-xs px-4 py-2 rounded-full font-medium shadow-lg">
                {liveFeedback}
              </span>
            </div>
          </div>

          <canvas ref={canvasRef} className="hidden" />

          {/* Action Button Row */}
          <div className="mt-4 w-full flex items-center justify-between gap-3">
            <button
              onClick={handleReset}
              className="px-4 py-2 text-xs font-semibold text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 flex items-center gap-1.5 transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Đặt lại từ đầu
            </button>

            {currentStep !== 'COMPLETED' && (
              <button
                onClick={handleManualCapture}
                className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-md shadow-blue-500/20"
              >
                <Camera className="w-4 h-4" />
                Chụp thủ công góc này
              </button>
            )}
          </div>
        </div>

        {/* Right: Captured Multi-Angle Thumbnails & Security */}
        <div className="space-y-4">
          <div className="bg-white dark:bg-slate-900 p-5 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              3 GÓC MẶT ĐÃ GHI NHẬN:
            </h3>

            {/* Thumbnail: Frontal */}
            <div className="flex items-center gap-3 p-2.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
              <div className="w-14 h-14 rounded-xl overflow-hidden bg-slate-900 flex items-center justify-center shrink-0">
                {frontalImage ? (
                  <img src={frontalImage} alt="Frontal" className="w-full h-full object-cover" />
                ) : (
                  <Camera className="w-5 h-5 text-slate-500" />
                )}
              </div>
              <div className="text-xs flex-1">
                <div className="font-bold text-slate-800 dark:text-slate-200">Góc 1: Trực diện</div>
                <div className="text-[10px] text-slate-400 mt-0.5">
                  {frontalImage ? '✅ Đã ghi nhận' : '⏳ Đang chờ chụp...'}
                </div>
              </div>
            </div>

            {/* Thumbnail: Left */}
            <div className="flex items-center gap-3 p-2.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
              <div className="w-14 h-14 rounded-xl overflow-hidden bg-slate-900 flex items-center justify-center shrink-0">
                {leftImage ? (
                  <img src={leftImage} alt="Left" className="w-full h-full object-cover" />
                ) : (
                  <Camera className="w-5 h-5 text-slate-500" />
                )}
              </div>
              <div className="text-xs flex-1">
                <div className="font-bold text-slate-800 dark:text-slate-200">Góc 2: Quay trái</div>
                <div className="text-[10px] text-slate-400 mt-0.5">
                  {leftImage ? '✅ Đã ghi nhận' : '⏳ Đang chờ chụp...'}
                </div>
              </div>
            </div>

            {/* Thumbnail: Right */}
            <div className="flex items-center gap-3 p-2.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
              <div className="w-14 h-14 rounded-xl overflow-hidden bg-slate-900 flex items-center justify-center shrink-0">
                {rightImage ? (
                  <img src={rightImage} alt="Right" className="w-full h-full object-cover" />
                ) : (
                  <Camera className="w-5 h-5 text-slate-500" />
                )}
              </div>
              <div className="text-xs flex-1">
                <div className="font-bold text-slate-800 dark:text-slate-200">Góc 3: Quay phải</div>
                <div className="text-[10px] text-slate-400 mt-0.5">
                  {rightImage ? '✅ Đã ghi nhận' : '⏳ Đang chờ chụp...'}
                </div>
              </div>
            </div>

            {/* Submit Action */}
            <button
              onClick={handleSubmitRegistration}
              disabled={!frontalImage || !leftImage || !rightImage || !padReady || !consentGiven || isProcessing}
              className="w-full py-3 px-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-2xl text-xs font-bold shadow-lg shadow-blue-500/25 transition-all flex items-center justify-center gap-2 disabled:opacity-40"
            >
              {isProcessing ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Đang kiểm tra và lưu hồ sơ...
                </>
              ) : (
                <>
                  <Lock className="w-4 h-4" />
                  {isUpdateMode ? 'Cập nhật khuôn mặt' : 'Đăng ký hồ sơ khuôn mặt'}
                </>
              )}
            </button>
          </div>

          {/* Consent Checkbox & Revoke Option */}
          <div className="p-4 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700 text-xs space-y-2">
            {isUpdateMode && (
              <label className="block font-medium text-slate-700 dark:text-slate-300">
                Mật khẩu hiện tại để xác thực lại
                <input
                  type="password"
                  autoComplete="current-password"
                  required
                  value={currentPassword}
                  onChange={(event) => setCurrentPassword(event.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </label>
            )}
            <label className="flex items-start gap-2 cursor-pointer font-medium text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={consentGiven}
                onChange={(e) => setConsentGiven(e.target.checked)}
                className="w-4 h-4 rounded text-blue-600 mt-0.5"
              />
              <span>
                Tôi đồng ý dùng ảnh để kiểm tra và tạo mẫu khuôn mặt mã hóa phục vụ xác minh điểm danh. Ảnh gốc không được lưu; mẫu sẽ bị vô hiệu hóa khi tôi thu hồi. Lịch sử điểm danh không bị xóa.
              </span>
            </label>
            <div className="pt-2 border-t border-slate-200 dark:border-slate-700 flex justify-between items-center text-[11px] text-slate-400">
              <span>Quyền riêng tư GDPR / An toàn thông tin</span>
              <button
                type="button"
                onClick={handleRevoke}
                className="text-red-500 hover:underline flex items-center gap-1 font-semibold"
              >
                <Trash2 className="w-3 h-3" /> Thu hồi dữ liệu
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Success Modal / Banner */}
      {registeredProfile && (
        <div className="p-6 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-300 dark:border-emerald-800 text-emerald-900 dark:text-emerald-100 rounded-3xl shadow-xl flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-emerald-600 text-white flex items-center justify-center shrink-0 shadow-md">
              <CheckCircle2 className="w-7 h-7" />
            </div>
            <div>
              <h3 className="text-base font-extrabold">{registeredProfile.message}</h3>
              <p className="text-xs opacity-90 mt-0.5">Bạn có thể thu hồi mẫu khuôn mặt bất cứ lúc nào trong trang này.</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default FaceRegistrationPage;
