import React, { useEffect, useState } from 'react';
import DataTable, { Column } from '../../components/DataTable';
import { AttendanceRecord } from '../../types';
import api from '../../services/api';
import { AlertCircle, Clock } from 'lucide-react';
import { formatDisplayDateTime, getAttendanceStatusBadgeClass, getAttendanceStatusLabel } from '../../utils/display';

interface StudentAttendanceRecord extends AttendanceRecord {
  section_code: string;
  subject_name: string;
  session_date: string;
}

export const StudentHistoryPage: React.FC = () => {
  const [records, setRecords] = useState<StudentAttendanceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    api.get('/attendance-records/me')
      .then((response) => {
        if (isMounted) setRecords(response.data);
      })
      .catch((requestError) => {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể tải lịch sử điểm danh.');
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false; };
  }, []);

  const columns: Column<StudentAttendanceRecord>[] = [
    {
      header: 'Mã phiên',
      accessorKey: 'session_code',
      cell: (i) => <span className="font-mono font-semibold text-slate-600 dark:text-slate-300">{i.session_code || '—'}</span>,
    },
    {
      header: 'Thời gian điểm danh',
      accessorKey: 'marked_at',
      cell: (i) => (
        <span className="text-xs text-slate-500">
          {formatDisplayDateTime(i.marked_at || i.session_date, '—')}
        </span>
      ),
    },
    {
      header: 'Môn học / Học phần',
      cell: (i) => <span className="font-semibold text-slate-900 dark:text-white">{i.subject_name} ({i.section_code})</span>,
    },
    {
      header: 'Kết quả điểm danh',
      accessorKey: 'attendance_status',
      cell: (i) => (
        <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-bold ${getAttendanceStatusBadgeClass(i.attendance_status)}`}>
          {getAttendanceStatusLabel(i.attendance_status)}
        </span>
      ),
    },
    {
      header: 'Lượt vào / ra',
      cell: (i) => (
        <div className="space-y-1 text-xs">
          {(['CHECK_IN', 'CHECK_OUT'] as const).map((roundType) => {
            const round = i.rounds?.find((item) => item.round_type === roundType);
            return (
              <div key={roundType}>
                <span className="text-slate-400">{roundType === 'CHECK_IN' ? 'Vào: ' : 'Ra: '}</span>
                <span className="font-medium">{round ? getAttendanceStatusLabel(round.attendance_status) : 'Chưa có dữ liệu lượt'}</span>
              </div>
            );
          })}
        </div>
      ),
    },
    {
      header: 'Phương thức',
      accessorKey: 'attendance_source',
      cell: (i) => (
        <span className="text-xs font-mono text-slate-500">
          {i.attendance_source === 'FACE' ? 'Nhận diện khuôn mặt AI' : i.attendance_source}
        </span>
      ),
    },
    {
      header: 'Độ khớp khuôn mặt',
      accessorKey: 'similarity_score',
      cell: (i) =>
        i.similarity_score !== null && i.similarity_score !== undefined ? (
          <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400">
            {(i.similarity_score * 100).toFixed(1)}%
          </span>
        ) : (
          <span className="text-slate-400">—</span>
        ),
    },
  ];

  return (
    <div className="p-6 lg:p-8 space-y-6 max-w-6xl mx-auto">
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2">
          <Clock className="w-7 h-7 text-blue-600" />
          LỊCH SỬ ĐIỂM DANH & BÁO CÁO CHUYÊN CẦN
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Theo dõi toàn bộ lịch sử điểm danh của cá nhân sinh viên qua các buổi học
        </p>
      </div>

      {error && <p role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error}</p>}
      {loading ? <p className="text-sm text-slate-500">Đang tải lịch sử điểm danh...</p> : <DataTable columns={columns} data={records} searchPlaceholder="Tìm kiếm buổi học..." />}
    </div>
  );
};

export default StudentHistoryPage;
