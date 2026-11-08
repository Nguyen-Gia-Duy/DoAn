import React, { useEffect, useRef, useState } from 'react';
import { WebcamCapture } from '../../components/WebcamCapture';
import api from '../../services/api';
import { CheckCircle2, AlertCircle, KeyRound } from 'lucide-react';

interface EligibleSession {
  session_code: string;
  section_code: string;
  subject_name: string;
  lecturer_name: string;
  session_date: string;
  room: string | null;
  scheduled_start_at: string;
  scheduled_end_at: string;
  current_round: 'CHECK_IN' | 'CHECK_OUT' | null;
}

type ChallengeAction = 'FRONTAL' | 'LEFT' | 'RIGHT';

export const FaceCheckInPage: React.FC = () => {
  const [sessionCode, setSessionCode] = useState('');
  const [eligibleSessions, setEligibleSessions] = useState<EligibleSession[]>([]);
  const [sessionListError, setSessionListError] = useState<string | null>(null);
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
    message: string;
    time?: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    api.get<EligibleSession[]>('/student/me/attendance-sessions')
      .then(({ data }) => {
        if (!active) return;
        setEligibleSessions(data);
        if (data.length === 1) setSessionCode(data[0].session_code);
      })
      .catch((error: unknown) => {
        if (!active) return;
        const detail = (error as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
        setSessionListError(typeof detail === 'string' ? detail : 'Không thể tải danh sách phiên đã ghi danh.');
      });
    return () => { active = false; };
  }, []);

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
        message: res.data?.message,
        time: res.data?.marked_at
          ? new Date(res.data.marked_at).toLocaleTimeString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })
          : undefined,
      });
    } catch (err: any) {
      setChallengeId(null);
      setChallengeActions([]);
      setChallengeFrames([]);
      setChallengeIndex(0);
      setCheckInResult({
        success: false,
        status: 'ERROR',
        message: err.response?.data?.detail || 'Không thể kết nối dịch vụ điểm danh. Vui lòng thử lại.',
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
    setCheckInResult(null);
    setIsProcessing(true);
    try {
      const { data } = await api.post('/attendance-records/challenge', {
        session_code: normalizedSessionCode,
      });
      setChallengeId(data.challenge_id);
      setChallengeActions(data.actions);
      setChallengeIndex(0);
      setChallengeFrames([]);
    } catch (error: any) {
      setCheckInResult({
        success: false,
        status: 'ERROR',
        message: error.response?.data?.detail || 'Không thể tạo challenge PAD.',
      });
    } finally {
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

  const selectedSession = eligibleSessions.find((session) => session.session_code === sessionCode);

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

      {/* Session code selection */}
      <div className="p-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs">
        <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5 flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-blue-600" />
          <span>Mã phiên</span>
        </label>
        {eligibleSessions.length > 0 && (
          <select
            value={eligibleSessions.some((session) => session.session_code === sessionCode) ? sessionCode : ''}
            onChange={(event) => {
              const selected = eligibleSessions.find((session) => session.session_code === event.target.value);
              if (selected) setSessionCode(selected.session_code);
            }}
            className="mb-3 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">Chọn buổi thuộc học phần đã ghi danh</option>
            {eligibleSessions.map((session) => (
              <option key={session.session_code} value={session.session_code}>
                {session.subject_name} · {session.section_code} · {session.session_code}
              </option>
            ))}
          </select>
        )}
        <div className="flex flex-col sm:flex-row items-center gap-2">
          <input
            type="text"
            required
            value={sessionCode}
            onChange={(e) => setSessionCode(e.target.value.toUpperCase())}
            placeholder="DD-ABC234"
            maxLength={9}
            autoComplete="off"
            className="w-full sm:flex-1 px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-mono font-bold tracking-wider text-slate-900 dark:text-white"
          />
        </div>
        {sessionListError && <p role="alert" className="mt-2 text-xs text-amber-700">{sessionListError} Bạn vẫn có thể nhập mã phiên do giảng viên cung cấp.</p>}
        {!eligibleSessions.length && !sessionListError && <p className="mt-2 text-xs text-slate-500">Không có phiên đang mở trong các lớp đã ghi danh. Có thể nhập mã phiên do giảng viên cung cấp.</p>}
        {selectedSession && (
          <div className="mt-4 rounded-xl bg-blue-50 p-4 text-sm dark:bg-blue-950/40">
            <p className="font-bold">{selectedSession.subject_name} · Lớp {selectedSession.section_code}</p>
            <p className="mt-1 text-slate-600 dark:text-slate-300">Giảng viên: {selectedSession.lecturer_name} · Ngày: {selectedSession.session_date} · Phòng: {selectedSession.room || 'Chưa cập nhật'}</p>
            <p className="mt-1 text-slate-600 dark:text-slate-300">Giờ học: {selectedSession.scheduled_start_at.slice(11, 16)}–{selectedSession.scheduled_end_at.slice(11, 16)} · Lượt hiện tại: {
              selectedSession.current_round === 'CHECK_IN' ? 'Đầu giờ'
                : selectedSession.current_round === 'CHECK_OUT' ? 'Cuối giờ'
                  : 'Chưa hoặc đã ngoài cửa sổ điểm danh'
            }</p>
          </div>
        )}
          {padNotice && (
            <p role="status" className={`mt-3 rounded-xl border p-3 text-xs ${padReady ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-red-300 bg-red-50 text-red-900'}`}>
              {padNotice}
            </p>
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
                {checkInResult.similarity_score && (
                  <span>
                    Độ khớp khuôn mặt: <strong>{(checkInResult.similarity_score * 100).toFixed(1)}%</strong>
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className={`px-4 py-2 rounded-2xl bg-white dark:bg-slate-900 border font-black text-sm ${checkInResult.success ? 'border-emerald-200 dark:border-emerald-700/60 text-emerald-600 dark:text-emerald-400' : 'border-red-200 dark:border-red-700/60 text-red-600 dark:text-red-400'}`}>
            {checkInResult.status === 'PRESENT' ? 'CÓ MẶT (PRESENT)' : checkInResult.status === 'LATE' ? 'ĐI MUỘN (LATE)' : 'CHƯA ĐIỂM DANH'}
          </div>
        </div>
      )}

      {/* Camera Live Stream */}
      <div className="p-6 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-xs">
        {!challengeId ? (
          <button
            type="button"
            onClick={() => void handleBeginChallenge()}
            disabled={!padReady || isProcessing}
            className="w-full rounded-xl bg-blue-600 px-5 py-3 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isProcessing ? 'Đang tạo challenge...' : 'Bắt đầu challenge PAD'}
          </button>
        ) : (
          <>
            <p className="mb-4 text-center text-sm font-semibold text-slate-700 dark:text-slate-200">
              Bước {challengeIndex + 1}/3 — {challengeActions[challengeIndex] === 'FRONTAL'
                ? 'nhìn thẳng'
                : challengeActions[challengeIndex] === 'LEFT' ? 'quay trái' : 'quay phải'}
            </p>
            <WebcamCapture
              key={`${challengeId}-${challengeIndex}`}
              challengeAction={challengeActions[challengeIndex]}
              onCapture={handleChallengeCapture}
              actionButtonText="Chụp bước challenge"
              isProcessing={isProcessing}
            />
          </>
        )}
      </div>
    </div>
  );
};

export default FaceCheckInPage;
