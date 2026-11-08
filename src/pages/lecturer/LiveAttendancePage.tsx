import React, { useEffect, useState } from 'react';
import {
  Camera,
  Play,
  Square,
  Users,
  CheckCircle2,
  Clock,
  XCircle,
  Edit3,
  ShieldCheck,
  AlertCircle,
} from 'lucide-react';
import api from '../../services/api';
import { AttendanceSession, AttendanceRecord, ClassSection, Schedule } from '../../types';

export const LiveAttendancePage: React.FC = () => {
  const [activeSession, setActiveSession] = useState<AttendanceSession | null>(null);
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [sections, setSections] = useState<ClassSection[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [selectedSectionId, setSelectedSectionId] = useState<number>(0);
  const [gracePeriod, setGracePeriod] = useState<number>(15);
  const [isAdjustModalOpen, setIsAdjustModalOpen] = useState<boolean>(false);
  const [selectedRecord, setSelectedRecord] = useState<AttendanceRecord | null>(null);
  const [adjustedStatus, setAdjustedStatus] = useState<string>('EXCUSED');
  const [adjustmentRound, setAdjustmentRound] = useState<string>('');
  const [adjustReason, setAdjustReason] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    Promise.all([api.get('/class-sections'), api.get('/attendance-sessions'), api.get('/schedules')])
      .then(([sectionResponse, sessionResponse, scheduleResponse]) => {
        if (!isMounted) return;
        const sectionList: ClassSection[] = sectionResponse.data;
        setSections(sectionList);
        setSchedules(scheduleResponse.data);
        setSelectedSectionId(sectionList[0]?.id || 0);
        setActiveSession(sessionResponse.data.find((session: AttendanceSession) => session.session_status === 'OPEN') || null);
      })
      .catch((requestError) => {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể tải dữ liệu điểm danh.');
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false; };
  }, []);

  useEffect(() => {
    if (!activeSession) {
      setRecords([]);
      return;
    }
    let isMounted = true;
    api.get(`/attendance-sessions/${activeSession.id}/records`)
      .then((response) => {
        if (isMounted) setRecords(response.data);
      })
      .catch((requestError) => {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể tải danh sách điểm danh.');
      });
    return () => { isMounted = false; };
  }, [activeSession?.id]);

  useEffect(() => {
    if (!activeSession || activeSession.session_status !== 'OPEN') return;
    let isMounted = true;
    const timer = window.setInterval(async () => {
      try {
        const [sessionsResponse, recordsResponse] = await Promise.all([
          api.get('/attendance-sessions'),
          api.get(`/attendance-sessions/${activeSession.id}/records`),
        ]);
        if (!isMounted) return;
        const updatedSession = sessionsResponse.data.find(
          (session: AttendanceSession) => session.id === activeSession.id,
        );
        if (updatedSession) setActiveSession(updatedSession);
        setRecords(recordsResponse.data);
      } catch (requestError: any) {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể đồng bộ trạng thái điểm danh.');
      }
    }, 10000);
    return () => {
      isMounted = false;
      window.clearInterval(timer);
    };
  }, [activeSession?.id, activeSession?.session_status]);

  // Mở phiên mới
  const handleOpenSession = async () => {
    if (!selectedSectionId) return;
    setError(null);
    setActionLoading(true);
    try {
      const now = new Date();
      const sessionDate = [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, '0'),
        String(now.getDate()).padStart(2, '0'),
      ].join('-');
      const weekday = ((now.getDay() + 6) % 7) + 1;
      const schedule = schedules.find((item) =>
        item.class_section_id === selectedSectionId &&
        item.weekday === weekday &&
        item.schedule_status === 'ACTIVE' &&
        item.effective_from <= sessionDate &&
        (!item.effective_until || item.effective_until >= sessionDate)
      );
      if (!schedule) throw new Error('Lớp học phần không có lịch ACTIVE áp dụng cho hôm nay.');
      const created = await api.post('/attendance-sessions/open', {
        class_section_id: selectedSectionId,
        schedule_id: schedule.id,
        session_date: sessionDate,
        late_after_minutes: gracePeriod,
      });
      const response = await api.get('/attendance-sessions');
      setActiveSession(response.data.find((session: AttendanceSession) => session.id === created.data.id) || null);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || requestError.message || 'Không thể mở phiên điểm danh.');
    } finally {
      setActionLoading(false);
    }
  };

  // Đóng phiên
  const handleCloseSession = async () => {
    if (!activeSession) return;
    setError(null);
    setActionLoading(true);
    try {
      const response = await api.post(`/attendance-sessions/${activeSession.id}/close`);
      setActiveSession({ ...activeSession, ...response.data });
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể đóng phiên điểm danh.');
    } finally {
      setActionLoading(false);
    }
  };

  // Điều chỉnh thủ công
  const handleSaveAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRecord) return;
    setError(null);
    setActionLoading(true);
    try {
      await api.post('/attendance-adjustments', {
        attendance_record_id: selectedRecord.id,
        new_status: adjustedStatus,
        reason: adjustReason.trim(),
        ...(adjustmentRound ? { round_type: adjustmentRound } : {}),
      });
      const response = await api.get(`/attendance-sessions/${selectedRecord.attendance_session_id}/records`);
      setRecords(response.data);
      setIsAdjustModalOpen(false);
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể cập nhật trạng thái điểm danh.');
    } finally {
      setActionLoading(false);
    }
  };

  const presentCount = records.filter((r) => r.attendance_status === 'PRESENT').length;
  const lateCount = records.filter((r) => r.attendance_status === 'LATE').length;
  const absentCount = records.filter((r) => r.attendance_status === 'ABSENT').length;

  if (loading) return <div className="p-8 text-sm text-slate-500">Đang tải dữ liệu điểm danh...</div>;

  return (
    <div className="p-6 lg:p-8 space-y-6">
      {/* Title */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            GIÁM SÁT ĐIỂM DANH TRỰC TIẾP (LIVE MONITOR)
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Mở phiên theo lịch học và giám sát kết quả điểm danh của sinh viên
          </p>
        </div>

        {activeSession && activeSession.session_status === 'OPEN' ? (
            <button
            onClick={handleCloseSession}
              disabled={actionLoading}
            className="px-4 py-2.5 bg-red-600 hover:bg-red-700 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-lg shadow-red-500/20 transition-all"
          >
            <Square className="w-4 h-4 fill-current" /> Đóng phiên điểm danh
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <select
              value={selectedSectionId}
              onChange={(e) => setSelectedSectionId(Number(e.target.value))}
              className="px-3 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-medium"
            >
              {sections.map((sec) => (
                <option key={sec.id} value={sec.id}>
                  {sec.section_code} - {sec.subject_name}
                </option>
              ))}
            </select>
            <button
              onClick={handleOpenSession}
              disabled={actionLoading || sections.length === 0}
              className="px-4 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-lg shadow-emerald-500/20 transition-all"
            >
              <Play className="w-4 h-4 fill-current" /> Khởi tạo & Mở phiên
            </button>
          </div>
        )}
      </div>

      {error && <p role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error}</p>}

      {/* Active Session Info Box */}
      {activeSession ? (
        <div className="p-6 bg-gradient-to-tr from-slate-900 to-blue-950 text-white rounded-3xl shadow-xl border border-blue-900/40 space-y-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-blue-900/60">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span
                  className={`w-3 h-3 rounded-full ${
                    activeSession.session_status === 'OPEN'
                      ? 'bg-emerald-500 animate-ping'
                      : 'bg-slate-500'
                  }`}
                />
                <span className="text-xs font-bold uppercase tracking-wider text-cyan-400">
                  {activeSession.session_status === 'OPEN'
                    ? 'PHIÊN ĐIỂM DANH ĐANG MỞ'
                    : 'PHIÊN ĐÃ KẾT THÚC'}
                </span>
              </div>
              <h2 className="text-xl font-extrabold">{activeSession.subject_name}</h2>
              <p className="text-xs text-slate-300 mt-0.5">
                Lớp học phần: <strong>{activeSession.section_code}</strong> | Giảng viên:{' '}
                {activeSession.lecturer_name}
              </p>
            </div>

            <div className="bg-slate-800/80 backdrop-blur-md px-5 py-3 rounded-2xl border border-slate-700 text-center">
              <span className="text-[10px] text-slate-400 uppercase tracking-widest block font-semibold">
                MÃ PHIÊN ĐIỂM DANH (CUNG CẤP CHO SINH VIÊN)
              </span>
              <span className="font-mono text-xl font-black text-amber-400 tracking-wider">
                {activeSession.session_code}
              </span>
              <span className="block mt-1 text-[10px] text-slate-400">
                Điểm danh lượt vào/ra theo cửa sổ giờ của máy chủ
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            {(['CHECK_IN', 'CHECK_OUT'] as const).map((roundType) => {
              const window = activeSession.round_windows?.[roundType];
              return (
                <div key={roundType} className="rounded-xl border border-slate-700 bg-slate-800/50 px-4 py-3">
                  <strong>{roundType === 'CHECK_IN' ? 'Lượt vào' : 'Lượt ra'}</strong>
                  <div className="mt-1 text-slate-300">
                    {window
                      ? `${new Date(window.opens_at).toLocaleTimeString('vi-VN')} – ${new Date(window.closes_at).toLocaleTimeString('vi-VN')}`
                      : 'Theo lịch học'}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Metrics Row */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div className="p-3.5 bg-slate-800/50 rounded-2xl border border-slate-700/60">
              <div className="text-xs text-slate-400">Tổng sĩ số</div>
              <div className="text-xl font-bold mt-1">{records.length} sinh viên</div>
            </div>
            <div className="p-3.5 bg-emerald-950/40 rounded-2xl border border-emerald-800/60 text-emerald-300">
              <div className="text-xs text-emerald-400">Có mặt đúng giờ</div>
              <div className="text-xl font-bold mt-1">{presentCount}</div>
            </div>
            <div className="p-3.5 bg-amber-950/40 rounded-2xl border border-amber-800/60 text-amber-300">
              <div className="text-xs text-amber-400">Đi muộn (Late)</div>
              <div className="text-xl font-bold mt-1">{lateCount}</div>
            </div>
            <div className="p-3.5 bg-red-950/40 rounded-2xl border border-red-800/60 text-red-300">
              <div className="text-xs text-red-400">Vắng mặt</div>
              <div className="text-xl font-bold mt-1">{absentCount}</div>
            </div>
          </div>
        </div>
      ) : (
        <div className="p-8 text-center bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl">
          <AlertCircle className="w-10 h-10 text-amber-500 mx-auto mb-2" />
          <h3 className="font-bold text-slate-800 dark:text-white">Chưa có phiên điểm danh nào đang mở</h3>
          <p className="text-xs text-slate-500 mt-1">Chọn lớp học phần và nhấn "Khởi tạo & Mở phiên" để bắt đầu.</p>
        </div>
      )}

      {/* Roster & Check-in Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs">
        <h3 className="text-base font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
          <Users className="w-4 h-4 text-slate-400" />
          Danh sách Sinh viên & Kết quả Nhận diện AI
        </h3>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 font-semibold uppercase">
                <th className="py-3 px-4">MSSV</th>
                <th className="py-3 px-4">Họ và tên</th>
                <th className="py-3 px-4">Trạng thái điểm danh</th>
                <th className="py-3 px-4">Lượt vào</th>
                <th className="py-3 px-4">Lượt ra</th>
                <th className="py-3 px-4">Thời gian nhận diện</th>
                <th className="py-3 px-4">Độ tương đồng AI</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {records.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="py-3.5 px-4 font-mono font-bold text-blue-600 dark:text-blue-400">
                    {r.student_code}
                  </td>
                  <td className="py-3.5 px-4 font-semibold text-slate-900 dark:text-white">
                    {r.student_name}
                  </td>
                  <td className="py-3.5 px-4">
                    {r.attendance_status === 'PRESENT' && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                        <CheckCircle2 className="w-3.5 h-3.5" /> CÓ MẶT
                      </span>
                    )}
                    {r.attendance_status === 'LATE' && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                        <Clock className="w-3.5 h-3.5" /> ĐI MUỘN
                      </span>
                    )}
                    {r.attendance_status === 'ABSENT' && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300">
                        <XCircle className="w-3.5 h-3.5" /> VẮNG MẶT
                      </span>
                    )}
                    {r.attendance_status === 'EXCUSED' && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300">
                        CÓ PHÉP
                      </span>
                    )}
                    {r.attendance_status === 'NEEDS_REVIEW' && (
                      <span className="inline-flex px-2.5 py-1 rounded-full text-[11px] font-bold bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        CHƯA CHỐT ĐỦ HAI LƯỢT
                      </span>
                    )}
                  </td>
                  {(['CHECK_IN', 'CHECK_OUT'] as const).map((roundType) => {
                    const round = r.rounds?.find((item) => item.round_type === roundType);
                    return (
                      <td key={roundType} className="py-3.5 px-4 text-slate-500">
                        {round
                          ? `${round.attendance_status}${round.marked_at ? ` · ${new Date(round.marked_at).toLocaleTimeString('vi-VN')}` : ''}`
                          : 'Chưa điểm danh'}
                      </td>
                    );
                  })}
                  <td className="py-3.5 px-4 text-slate-500">
                    {r.marked_at ? new Date(r.marked_at).toLocaleTimeString('vi-VN') : '—'}
                  </td>
                  <td className="py-3.5 px-4">
                    {r.similarity_score !== null && r.similarity_score !== undefined ? (
                      <span className="font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                        {(r.similarity_score * 100).toFixed(1)}%
                      </span>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="py-3.5 px-4 text-right">
                    <button
                      onClick={() => {
                        setSelectedRecord(r);
                        setAdjustedStatus(r.attendance_status);
                        setAdjustmentRound('');
                        setIsAdjustModalOpen(true);
                      }}
                      className="p-1.5 text-slate-500 hover:text-blue-600 dark:hover:text-blue-400 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                      title="Điều chỉnh thủ công"
                    >
                      <Edit3 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Điều chỉnh điểm danh */}
      {isAdjustModalOpen && selectedRecord && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-800">
            <h3 className="text-base font-bold text-slate-900 dark:text-white mb-2">
              Điều chỉnh trạng thái điểm danh
            </h3>
            <p className="text-xs text-slate-500 mb-4">
              Sinh viên: <strong>{selectedRecord.student_name}</strong> ({selectedRecord.student_code})
            </p>

            <form onSubmit={handleSaveAdjustment} className="space-y-4 text-xs">
              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Phạm vi điều chỉnh</label>
                <select
                  value={adjustmentRound}
                  onChange={(e) => setAdjustmentRound(e.target.value)}
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                >
                  <option value="">Tổng hợp cả buổi</option>
                  <option value="CHECK_IN">Riêng lượt vào</option>
                  <option value="CHECK_OUT">Riêng lượt ra</option>
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Trạng thái mới</label>
                <select
                  value={adjustedStatus}
                  onChange={(e) => setAdjustedStatus(e.target.value)}
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                >
                  <option value="PRESENT">Có mặt (PRESENT)</option>
                  <option value="LATE">Đi muộn (LATE)</option>
                  <option value="ABSENT">Vắng mặt (ABSENT)</option>
                  <option value="EXCUSED">Nghỉ có phép (EXCUSED)</option>
                  <option value="NEEDS_REVIEW">Cần xem xét lại (NEEDS_REVIEW)</option>
                </select>
              </div>

              <div>
                <label className="font-semibold text-slate-700 dark:text-slate-300">Lý do điều chỉnh (Bắt buộc theo chuẩn audit)</label>
                <textarea
                  rows={3}
                  required
                  value={adjustReason}
                  onChange={(e) => setAdjustReason(e.target.value)}
                  placeholder="VD: Sinh viên xin phép qua email / Thiết bị camera gặp sự cố"
                  className="mt-1 w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div className="flex justify-end gap-2 mt-6">
                <button
                  type="button"
                  onClick={() => setIsAdjustModalOpen(false)}
                  className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={actionLoading || !adjustReason.trim()}
                  className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold"
                >
                  Lưu thay đổi
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

export default LiveAttendancePage;
