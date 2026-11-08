import React, { FormEvent, useCallback, useEffect, useState } from 'react';
import axios from 'axios';
import { AlertCircle, FileCheck2, Send } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import api from '../services/api';

type AttendanceStatus = 'PRESENT' | 'LATE' | 'ABSENT' | 'EXCUSED' | 'NEEDS_REVIEW';
type RoundType = 'CHECK_IN' | 'CHECK_OUT';

interface AttendanceRound {
  round_type: RoundType;
  attendance_status: AttendanceStatus;
}

interface StudentAttendance {
  id: number;
  session_code: string;
  section_code: string;
  subject_name: string;
  session_date: string;
  attendance_status: AttendanceStatus;
  rounds: AttendanceRound[];
}

interface ReviewRequest {
  id: number;
  attendance_record_id: number;
  round_type: RoundType | null;
  reason: string;
  request_status: 'PENDING' | 'ACCEPTED' | 'REJECTED';
  response: string | null;
  current_status: AttendanceStatus;
  before_status: AttendanceStatus | null;
  after_status: AttendanceStatus | null;
  session_code?: string;
  section_code?: string;
  subject_name?: string;
  session_date?: string;
  student_code?: string;
  student_name?: string;
}

const statusNames: Record<AttendanceStatus, string> = {
  PRESENT: 'Có mặt',
  LATE: 'Đi muộn',
  ABSENT: 'Vắng',
  EXCUSED: 'Có phép',
  NEEDS_REVIEW: 'Cần xem xét',
};

const errorMessage = (error: unknown) =>
  axios.isAxiosError(error)
    ? error.response?.data?.detail || 'Không thể thực hiện yêu cầu.'
    : 'Không thể thực hiện yêu cầu.';

export const AttendanceReviewsPage: React.FC = () => {
  const { activeRole } = useAuth();
  const isStudent = activeRole === 'STUDENT';
  const [records, setRecords] = useState<StudentAttendance[]>([]);
  const [requests, setRequests] = useState<ReviewRequest[]>([]);
  const [recordId, setRecordId] = useState('');
  const [roundType, setRoundType] = useState('');
  const [reason, setReason] = useState('');
  const [responses, setResponses] = useState<Record<number, string>>({});
  const [newStatuses, setNewStatuses] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (isStudent) {
        const [history, reviewList] = await Promise.all([
          api.get<StudentAttendance[]>('/attendance-records/me'),
          api.get<ReviewRequest[]>('/attendance-reviews/me'),
        ]);
        setRecords(history.data);
        setRequests(reviewList.data);
      } else {
        const { data } = await api.get<ReviewRequest[]>('/attendance-reviews');
        setRequests(data);
      }
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [isStudent]);

  useEffect(() => { void load(); }, [load]);

  const submitRequest = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await api.post('/attendance-reviews/me', {
        attendance_record_id: Number(recordId),
        round_type: roundType || null,
        reason,
      });
      setReason('');
      setMessage('Đề nghị đã được gửi để giảng viên phụ trách hoặc quản trị viên xem xét.');
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  const decide = async (request: ReviewRequest, decision: 'ACCEPTED' | 'REJECTED') => {
    const response = responses[request.id]?.trim();
    if (!response) {
      setError(`Nhập phản hồi cho đề nghị #${request.id} trước khi xử lý.`);
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await api.post(`/attendance-reviews/${request.id}/decision`, {
        request_status: decision,
        response,
        new_status: decision === 'ACCEPTED' ? newStatuses[request.id] || null : null,
      });
      setMessage(`Đã ${decision === 'ACCEPTED' ? 'chấp nhận' : 'từ chối'} đề nghị.`);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="p-8 text-sm text-slate-500">Đang tải đề nghị xem xét...</div>;

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6 lg:p-8">
      <header>
        <h1 className="flex items-center gap-2 text-2xl font-black"><FileCheck2 className="h-6 w-6 text-blue-600" />Đề nghị xem xét điểm danh</h1>
        <p className="mt-2 text-sm text-slate-500">
          {isStudent ? 'Gửi đề nghị cho bản ghi của bạn và theo dõi phản hồi.' : 'Chỉ đề nghị thuộc lớp do bạn phụ trách mới được phép xử lý.'}
        </p>
      </header>

      {(error || message) && (
        <div role={error ? 'alert' : 'status'} className={`rounded-xl p-3 text-sm ${error ? 'bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-200' : 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-200'}`}>
          {error ? <AlertCircle className="mr-2 inline h-4 w-4" /> : null}{error || message}
        </div>
      )}

      {isStudent && (
        <form onSubmit={submitRequest} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="font-bold">Tạo đề nghị</h2>
          <label className="block text-sm font-medium">Buổi điểm danh
            <select required value={recordId} onChange={(event) => { setRecordId(event.target.value); setRoundType(''); }} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950">
              <option value="">Chọn buổi của bạn</option>
              {records.map((record) => (
                <option key={record.id} value={record.id}>{record.session_date} · {record.subject_name} ({record.section_code}) · {record.session_code}</option>
              ))}
            </select>
          </label>
          <label className="block text-sm font-medium">Nội dung cần xem xét
            <select value={roundType} onChange={(event) => setRoundType(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950">
              <option value="">Kết quả tổng hợp cả buổi</option>
              {(records.find((record) => String(record.id) === recordId)?.rounds || []).map((round) => (
                <option key={round.round_type} value={round.round_type}>
                  {round.round_type === 'CHECK_IN' ? 'Lượt đầu giờ' : 'Lượt cuối giờ'} — {statusNames[round.attendance_status]}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm font-medium">Lý do (tối thiểu 10 ký tự)
            <textarea required minLength={10} maxLength={1000} value={reason} onChange={(event) => setReason(event.target.value)} rows={4} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950" />
          </label>
          <button disabled={busy || records.length === 0} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"><Send className="h-4 w-4" />Gửi đề nghị</button>
          {records.length === 0 && <p className="text-sm text-slate-500">Chưa có buổi đã chốt để gửi đề nghị.</p>}
        </form>
      )}

      <section className="space-y-4">
        <h2 className="text-lg font-bold">{isStudent ? 'Đề nghị của tôi' : 'Đề nghị trong phạm vi được phân công'}</h2>
        {requests.length ? requests.map((request) => (
          <article key={request.id} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="font-bold">{request.subject_name || 'Buổi điểm danh'} ({request.section_code || '—'}) · {request.session_code || 'Buổi học'}</h3>
                <p className="mt-1 text-xs text-slate-500">{request.session_date || ''}{request.student_name ? ` · ${request.student_name} (${request.student_code})` : ''}</p>
                <p className="mt-2 text-sm"><strong>Lý do:</strong> {request.reason}</p>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
                  {request.round_type ? `${request.round_type === 'CHECK_IN' ? 'Đầu giờ' : 'Cuối giờ'} · ` : 'Tổng hợp · '}
                  Hiện tại: {statusNames[request.current_status]}
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold dark:bg-slate-800">
                {request.request_status === 'PENDING' ? 'Chờ xử lý' : request.request_status === 'ACCEPTED' ? 'Đã chấp nhận' : 'Đã từ chối'}
              </span>
            </div>
            {request.response && <p className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800"><strong>Phản hồi:</strong> {request.response}</p>}
            {request.before_status && request.after_status && (
              <p className="text-xs text-slate-500">Trước: {statusNames[request.before_status]} · Sau: {statusNames[request.after_status]}</p>
            )}
            {!isStudent && request.request_status === 'PENDING' && (
              <div className="space-y-3 border-t border-slate-100 pt-3 dark:border-slate-800">
                <label className="block text-sm font-medium">Trạng thái sau khi chấp nhận
                  <select value={newStatuses[request.id] || ''} onChange={(event) => setNewStatuses((current) => ({ ...current, [request.id]: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950">
                    <option value="">Chọn trạng thái kết quả</option>
                    {Object.entries(statusNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                </label>
                <label className="block text-sm font-medium">Phản hồi
                  <textarea maxLength={1000} value={responses[request.id] || ''} onChange={(event) => setResponses((current) => ({ ...current, [request.id]: event.target.value }))} rows={2} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950" />
                </label>
                <div className="flex flex-wrap gap-2">
                  <button disabled={busy} onClick={() => void decide(request, 'ACCEPTED')} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">Chấp nhận và cập nhật kết quả</button>
                  <button disabled={busy} onClick={() => void decide(request, 'REJECTED')} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-60 dark:border-slate-700">Từ chối</button>
                </div>
              </div>
            )}
          </article>
        )) : <p className="rounded-2xl border border-dashed border-slate-300 p-6 text-sm text-slate-500">Chưa có đề nghị nào.</p>}
      </section>
    </div>
  );
};

export default AttendanceReviewsPage;
