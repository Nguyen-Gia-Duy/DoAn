import React, { useEffect, useRef, useState } from 'react';
import { WebcamCapture } from '../../components/WebcamCapture';
import api from '../../services/api';
import { CheckCircle2, AlertCircle, KeyRound } from 'lucide-react';

interface ValidatedSession {
  session_code: string;
  section_code: string;
  subject_name: string;
  session_date: string;
  scheduled_start_at: string;
  scheduled_end_at: string;
  session_status: string;
  round_type: 'CHECK_IN' | 'CHECK_OUT' | null;
}

type ChallengeAction = 'FRONTAL' | 'LEFT' | 'RIGHT';
type AttendanceState =
  | 'READY_FOR_CHECK_IN'
  | 'WAITING_FOR_CHECK_OUT'
  | 'READY_FOR_CHECK_OUT'
  | 'ALL_ROUNDS_COMPLETED'
  | 'WAITING_FOR_CHECK_IN'
  | 'CHECK_IN_WINDOW_CLOSED'
  | 'CHECK_OUT_WINDOW_CLOSED';
type CheckInErrorType =
  | 'PAD_FAILED'
  | 'FACE_MISMATCH'
  | 'IMAGE_QUALITY'
  | 'CHALLENGE_INVALID'
  | 'CAMERA_ERROR'
  | 'SERVER_ERROR'
  | 'REQUEST_REJECTED';

interface RoundResult {
  completed: boolean;
  attendance_status: string | null;
  marked_at: string | null;
}

const EMPTY_ROUNDS: Record<'CHECK_IN' | 'CHECK_OUT', RoundResult> = {
  CHECK_IN: { completed: false, attendance_status: null, marked_at: null },
  CHECK_OUT: { completed: false, attendance_status: null, marked_at: null },
};

const attendanceStateMessages: Record<AttendanceState, string> = {
  READY_FOR_CHECK_IN: 'Đã đến thời gian điểm danh đầu giờ.',
  WAITING_FOR_CHECK_OUT: 'Đã ghi nhận CHECK_IN. Vui lòng chờ cửa sổ CHECK_OUT.',
  READY_FOR_CHECK_OUT: 'Đã đến thời gian điểm danh cuối giờ.',
  ALL_ROUNDS_COMPLETED: 'Bạn đã hoàn thành cả CHECK_IN và CHECK_OUT.',
  WAITING_FOR_CHECK_IN: 'Chưa đến cửa sổ điểm danh đầu giờ.',
  CHECK_IN_WINDOW_CLOSED: 'Cửa sổ CHECK_IN đã đóng.',
  CHECK_OUT_WINDOW_CLOSED: 'Cửa sổ CHECK_OUT đã đóng.',
};

const checkInErrorLabels: Record<CheckInErrorType, string> = {
  PAD_FAILED: 'PAD không xác nhận được ảnh là khuôn mặt trực tiếp.',
  FACE_MISMATCH: 'Khuôn mặt không khớp hồ sơ đã đăng ký.',
  IMAGE_QUALITY: 'Ảnh hoặc tư thế chưa đạt yêu cầu.',
  CHALLENGE_INVALID: 'Challenge không hợp lệ, đã dùng hoặc hết hạn.',
  CAMERA_ERROR: 'Camera không hoạt động.',
  SERVER_ERROR: 'Máy chủ không thể xử lý yêu cầu.',
  REQUEST_REJECTED: 'Yêu cầu điểm danh bị từ chối.',
};

const classifyCheckInError = (error: unknown) => {
  const response = (typeof error === 'object' && error !== null
    ? error as {
      response?: {
        status?: number;
        data?: { detail?: unknown };
      };
    }
    : undefined)?.response;
  const detail = response?.data?.detail;
  const message = typeof detail === 'string'
    ? detail
    : 'Không thể kết nối dịch vụ điểm danh. Vui lòng thử lại.';
  const normalized = message.toLocaleLowerCase('vi');
  let type: CheckInErrorType = 'REQUEST_REJECTED';
  if (!response || (response.status !== undefined && response.status >= 500)) {
    type = 'SERVER_ERROR';
  } else if (normalized.includes('pad') || normalized.includes('giả mạo')) {
    type = 'PAD_FAILED';
  } else if (normalized.includes('không khớp') || normalized.includes('ngưỡng yêu cầu')) {
    type = 'FACE_MISMATCH';
  } else if (
    normalized.includes('chất lượng')
    || normalized.includes('phát hiện')
    || normalized.includes('challenge yêu cầu nhìn')
  ) {
    type = 'IMAGE_QUALITY';
  } else if (normalized.includes('challenge')) {
    type = 'CHALLENGE_INVALID';
  }
  return { type, message };
};

export const FaceCheckInPage: React.FC = () => {
  const [sessionCode, setSessionCode] = useState('');
  const [validatedSession, setValidatedSession] = useState<ValidatedSession | null>(null);
  const [attendanceState, setAttendanceState] = useState<AttendanceState | null>(null);
  const [roundResults, setRoundResults] = useState(EMPTY_ROUNDS);
  const [padReady, setPadReady] = useState(false);
  const [padNotice, setPadNotice] = useState<string | null>(null);
  const [challengeId, setChallengeId] = useState<string | null>(null);
  const [challengeActions, setChallengeActions] = useState<ChallengeAction[]>([]);
  const [challengeIndex, setChallengeIndex] = useState(0);
  const [challengeFrames, setChallengeFrames] = useState<string[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const requestInProgress = useRef(false);
  const [checkInResult, setCheckInResult] = useState<{
    success: boolean;
    status: string;
    round_type?: string;
    similarity_score?: number;
    errorType?: CheckInErrorType;
    message: string;
    time?: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    api.get('/health')
      .then(({ data }) => {
        if (!active) return;
        const modelReady = data.pad_model?.available === true;
        const challengeReady = data.face_challenge === 'ready';
        const ready = modelReady && challengeReady;
        setPadReady(ready);
        if (!ready) {
          setPadNotice(!modelReady
            ? `Model PAD chưa sẵn sàng: ${data.pad_model?.reason || 'máy chủ không cung cấp trạng thái khả dụng.'}`
            : `Schema challenge chưa sẵn sàng: ${(data.face_challenge_schema_missing || []).join(', ') || 'máy chủ chưa xác nhận bảng challenge'}.`);
        } else if (data.pad_model?.evaluation_status !== 'evaluated') {
          setPadNotice('Model đã nạp và chạy được; chưa có đánh giá thực nghiệm trên camera/ảnh của môi trường này.');
        }
      })
      .catch(() => {
        if (active) {
          setPadReady(false);
          setPadNotice('Không thể kiểm tra trạng thái PAD từ máy chủ.');
        }
      });
    return () => { active = false; };
  }, []);

  const handleCheckIn = async (challenge: string, frames: string[]) => {
    if (requestInProgress.current) return;
    const normalizedSessionCode = sessionCode.trim().toUpperCase();
    if (!/^DD-[A-HJ-NP-Z2-9]{6}$/.test(normalizedSessionCode)) {
      setCheckInResult({
        success: false,
        status: 'ERROR',
        message: 'Mã phiên gồm tiền tố DD- và 6 ký tự chữ/số. Hãy kiểm tra mã giảng viên cung cấp.',
      });
      return;
    }

    requestInProgress.current = true;
    setIsProcessing(true);
    setCheckInResult(null);

    try {
      const res = await api.post('/attendance-records/check-in-face', {
        session_code: normalizedSessionCode,
        challenge_id: challenge,
        challenge_frames: frames,
        device_info: navigator.userAgent.slice(0, 50),
      });
      setChallengeId(null);
      setChallengeActions([]);
      setChallengeFrames([]);

      setCheckInResult({
        success: true,
        status: res.data?.attendance_status || 'PRESENT',
        round_type: res.data?.round_type,
        similarity_score: res.data?.similarity_score,
        message:
  res.data?.round_type === 'CHECK_IN'
    ? 'Điểm danh đầu giờ thành công!'
    : res.data?.round_type === 'CHECK_OUT'
      ? 'Điểm danh cuối giờ thành công!'
      : 'Điểm danh thành công!',
        time: res.data?.marked_at
          ? new Date(res.data.marked_at).toLocaleTimeString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })
          : undefined,
      });
      setAttendanceState(res.data?.attendance_state ?? null);
      setRoundResults(res.data?.rounds ?? EMPTY_ROUNDS);
    } catch (err: unknown) {
      setChallengeId(null);
      setChallengeActions([]);
      setChallengeFrames([]);
      setChallengeIndex(0);
      const { type, message } = classifyCheckInError(err);
      setCheckInResult({
        success: false,
        status: 'ERROR',
        errorType: type,
        message,
      });
    } finally {
      requestInProgress.current = false;
      setIsProcessing(false);
    }
  };

  const handleBeginChallenge = async () => {
    if (!padReady) {
      setCheckInResult({
        success: false,
        status: 'ERROR',
        message: padNotice || 'Model PAD chưa sẵn sàng.',
      });
      return;
    }
    if (requestInProgress.current) return;
    const normalizedSessionCode = sessionCode.trim().toUpperCase();
    if (!/^DD-[A-HJ-NP-Z2-9]{6}$/.test(normalizedSessionCode)) {
      setCheckInResult({
        success: false,
        status: 'ERROR',
        message: 'Hãy nhập mã phiên hợp lệ trước khi bắt đầu challenge.',
      });
      return;
    }
    requestInProgress.current = true;
    setCheckInResult(null);
    setIsProcessing(true);
    try {
      const { data } = await api.post('/attendance-records/challenge', {
        session_code: normalizedSessionCode,
      });
      const allowedStates: AttendanceState[] = [
        'READY_FOR_CHECK_IN',
        'WAITING_FOR_CHECK_OUT',
        'READY_FOR_CHECK_OUT',
        'ALL_ROUNDS_COMPLETED',
        'WAITING_FOR_CHECK_IN',
        'CHECK_IN_WINDOW_CLOSED',
        'CHECK_OUT_WINDOW_CLOSED',
      ];
      if (
        !data.session
        || !allowedStates.includes(data.attendance_state)
        || !data.rounds?.CHECK_IN
        || !data.rounds?.CHECK_OUT
      ) {
        setChallengeId(null);
        setChallengeActions([]);
        setCheckInResult({
          success: false,
          status: 'ERROR',
          errorType: 'SERVER_ERROR',
          message: 'Phản hồi trạng thái điểm danh từ máy chủ không hợp lệ.',
        });
        return;
      }
      setValidatedSession(data.session);
      setAttendanceState(data.attendance_state);
      setRoundResults(data.rounds);
      if (
        data.attendance_state !== 'READY_FOR_CHECK_IN'
        && data.attendance_state !== 'READY_FOR_CHECK_OUT'
      ) {
        setChallengeId(null);
        setChallengeActions([]);
        setChallengeFrames([]);
        setChallengeIndex(0);
        return;
      }
      const validActions = Array.isArray(data.actions)
        && data.actions.length === 3
        && data.actions.every((action: string) => ['FRONTAL', 'LEFT', 'RIGHT'].includes(action))
        && new Set(data.actions).size === 3;
      const expectedRound = data.attendance_state === 'READY_FOR_CHECK_IN'
        ? 'CHECK_IN'
        : 'CHECK_OUT';
      if (
        typeof data.challenge_id !== 'string'
        || !data.challenge_id
        || !validActions
        || data.round_type !== expectedRound
      ) {
        setChallengeId(null);
        setChallengeActions([]);
        setCheckInResult({
          success: false,
          status: 'ERROR',
          errorType: 'CHALLENGE_INVALID',
          message: 'Challenge PAD từ máy chủ thiếu thông tin hoặc không hợp lệ.',
        });
        return;
      }
      setChallengeId(data.challenge_id);
      setChallengeActions(data.actions);
      setChallengeIndex(0);
      setChallengeFrames([]);
    } catch (error: unknown) {
      const { type, message } = classifyCheckInError(error);
      setCheckInResult({
        success: false,
        status: 'ERROR',
        errorType: type,
        message,
      });
    } finally {
      requestInProgress.current = false;
      setIsProcessing(false);
    }
  };

  const handleChallengeCapture = (frame: string) => {
    if (!challengeId) return;
    const updatedFrames = [...challengeFrames, frame];
    if (updatedFrames.length < challengeActions.length) {
      setChallengeFrames(updatedFrames);
      setChallengeIndex(updatedFrames.length);
      return;
    }
    setChallengeFrames(updatedFrames);
    void handleCheckIn(challengeId, updatedFrames);
  };

  const handleCameraError = (message: string) => {
    setChallengeId(null);
    setChallengeActions([]);
    setChallengeFrames([]);
    setChallengeIndex(0);
    setCheckInResult({
      success: false,
      status: 'CAMERA_ERROR',
      errorType: 'CAMERA_ERROR',
      message,
    });
  };

  const handleCancelChallenge = () => {
    if (requestInProgress.current) return;
    setChallengeId(null);
    setChallengeActions([]);
    setChallengeFrames([]);
    setChallengeIndex(0);
    setCheckInResult({
      success: false,
      status: 'CANCELLED',
      errorType: 'REQUEST_REJECTED',
      message: 'Đã kết thúc lượt xác thực. Bạn có thể thử lại.',
    });
  };

  const selectedSession = validatedSession;

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto space-y-6">
      {/* Title */}
      <div className="text-center sm:text-left">
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2 justify-center sm:justify-start">
          <CheckCircle2 className="w-7 h-7 text-emerald-600" />
          ĐIỂM DANH BẰNG NHẬN DIỆN KHUÔN MẶT AI
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Nhập mã phiên do giảng viên cung cấp. Máy chủ sẽ kiểm tra quyền tham gia và thời hạn.
        </p>
      </div>

      {/* Session code entry */}
      <div className="p-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs">
        <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5 flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-blue-600" />
          <span>Mã phiên</span>
        </label>
        <div className="flex flex-col sm:flex-row items-center gap-2">
          <input
            type="text"
            required
            disabled={!!challengeId || isProcessing}
            value={sessionCode}
            onChange={(e) => {
              setSessionCode(e.target.value.toUpperCase());
              setValidatedSession(null);
              setAttendanceState(null);
              setRoundResults(EMPTY_ROUNDS);
            }}
            placeholder="DD-ABC234"
            maxLength={9}
            autoComplete="off"
            className="w-full sm:flex-1 px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-mono font-bold tracking-wider text-slate-900 dark:text-white"
          />
        </div>
        {selectedSession && (
          <div className="mt-4 rounded-xl bg-blue-50 p-4 text-sm dark:bg-blue-950/40">
            <p className="font-bold">{selectedSession.subject_name} · Lớp {selectedSession.section_code}</p>
            <p className="mt-1 text-slate-600 dark:text-slate-300">Ngày: {selectedSession.session_date}</p>
            <p className="mt-1 text-slate-600 dark:text-slate-300">Giờ học: {selectedSession.scheduled_start_at.slice(11, 16)}–{selectedSession.scheduled_end_at.slice(11, 16)} · Lượt đã xác minh: {
              selectedSession.round_type === 'CHECK_IN'
                ? 'Đầu giờ'
                : selectedSession.round_type === 'CHECK_OUT' ? 'Cuối giờ' : 'Chưa có'
            }</p>
            <p className="mt-1 text-slate-600 dark:text-slate-300">Trạng thái phiên: {selectedSession.session_status === 'OPEN' ? 'Đang mở' : selectedSession.session_status}</p>
            {attendanceState && (
              <p role="status" className="mt-2 font-semibold text-blue-700 dark:text-blue-300">
                {attendanceStateMessages[attendanceState]}
              </p>
            )}
          </div>
        )}
        {validatedSession && (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {(['CHECK_IN', 'CHECK_OUT'] as const).map((round) => (
              <div key={round} className="rounded-xl border border-slate-200 p-3 dark:border-slate-700">
                <p className="text-sm font-bold text-slate-800 dark:text-slate-100">
                  {round === 'CHECK_IN' ? 'CHECK_IN · Đầu giờ' : 'CHECK_OUT · Cuối giờ'}
                </p>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                  {roundResults[round].completed
                    ? `${roundResults[round].attendance_status === 'LATE' ? 'Đi muộn' : 'Đã ghi nhận'}${roundResults[round].marked_at ? ` · ${new Date(roundResults[round].marked_at).toLocaleTimeString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })}` : ''}`
                    : roundResults[round].attendance_status
                      ? `Chưa hoàn tất · ${roundResults[round].attendance_status}`
                      : 'Chưa điểm danh'}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Result Card */}
      {checkInResult && (
        <div
          className={`p-6 rounded-3xl border shadow-lg flex flex-col sm:flex-row items-center justify-between gap-4 ${
            checkInResult.success
              ? 'bg-emerald-50 dark:bg-emerald-950/50 border-emerald-300 dark:border-emerald-800 text-emerald-900 dark:text-emerald-100'
              : 'bg-red-50 dark:bg-red-950/50 border-red-300 dark:border-red-800 text-red-900 dark:text-red-100'
          }`}
        >
          <div className="flex items-center gap-4">
            <div className={`w-12 h-12 rounded-2xl text-white flex items-center justify-center shrink-0 shadow-md ${checkInResult.success ? 'bg-emerald-500' : 'bg-red-500'}`}>
              {checkInResult.success ? <CheckCircle2 className="w-7 h-7" /> : <AlertCircle className="w-7 h-7" />}
            </div>
            <div>
              {!checkInResult.success && checkInResult.errorType && (
                <div className="mb-1 text-xs font-bold uppercase tracking-wide">
                  {checkInErrorLabels[checkInResult.errorType]}
                </div>
              )}
              <div className="text-base font-extrabold">{checkInResult.message}</div>
              <div className="text-xs opacity-90 mt-1 flex items-center gap-3">
                <span>
                  Thời gian: <strong>{checkInResult.time}</strong>
                </span>
                {checkInResult.round_type && (
                  <span>
                    Lượt: <strong>{checkInResult.round_type === 'CHECK_IN' ? 'Vào' : 'Ra'}</strong>
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className={`px-4 py-2 rounded-2xl bg-white dark:bg-slate-900 border font-black text-sm ${checkInResult.success ? 'border-emerald-200 dark:border-emerald-700/60 text-emerald-600 dark:text-emerald-400' : 'border-red-200 dark:border-red-700/60 text-red-600 dark:text-red-400'}`}>
            {checkInResult.status === 'PRESENT'
  ? 'CÓ MẶT'
  : checkInResult.status === 'LATE'
    ? 'ĐI MUỘN'
    : 'CHƯA ĐIỂM DANH'}
          </div>
        </div>
      )}

      {/* Camera Live Stream */}
      <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs">
        {!challengeId ? (
          <button
            type="button"
            onClick={() => void handleBeginChallenge()}
            disabled={!padReady || isProcessing || attendanceState === 'ALL_ROUNDS_COMPLETED'}
            className="w-full rounded-xl bg-blue-600 px-5 py-3 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isProcessing
              ? 'Đang xác thực phiên...'
              : attendanceState === 'ALL_ROUNDS_COMPLETED'
                ? 'Đã hoàn thành đủ hai lượt'
                : checkInResult && !checkInResult.success
                  ? 'Thử lại'
                  : attendanceState === 'WAITING_FOR_CHECK_OUT'
                    || attendanceState === 'WAITING_FOR_CHECK_IN'
                    || attendanceState?.endsWith('_WINDOW_CLOSED')
                      ? 'Kiểm tra trạng thái điểm danh'
                      : 'Bắt đầu điểm danh tự động'}
          </button>
        ) : (
          <>
            <p className="mb-4 text-center text-sm font-semibold text-slate-700 dark:text-slate-200">
              Bước {challengeIndex + 1}/3 — {challengeActions[challengeIndex] === 'FRONTAL'
                ? 'nhìn thẳng'
                : challengeActions[challengeIndex] === 'LEFT' ? 'quay trái' : 'quay phải'}
            </p>
            <p className="mb-4 text-center text-xs text-slate-600 dark:text-slate-300">
              Giữ đúng tư thế theo hướng dẫn. Camera tự thu thập khung hình; không cần chụp thủ công.
            </p>
            <WebcamCapture
              key={`${challengeId}-${challengeIndex}`}
              challengeAction={challengeActions[challengeIndex]}
              onCapture={handleChallengeCapture}
              onCameraError={handleCameraError}
              isProcessing={isProcessing}
              autoCapture
            />
            <button
              type="button"
              onClick={handleCancelChallenge}
              disabled={isProcessing}
              className="mt-4 w-full rounded-xl border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200"
            >
              Kết thúc lượt / thử lại
            </button>
          </>
        )}
      </div>
    </div>
  );
};

export default FaceCheckInPage;
