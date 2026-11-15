import React, { useEffect, useState } from 'react';
import DataTable, { Column } from '../../components/DataTable';
import { AuditLog } from '../../types';
import api from '../../services/api';
import { AlertCircle, FileText } from 'lucide-react';
import { formatDisplayDateTime, getAuditActionLabel, getAuditEntityLabel } from '../../utils/display';

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    api.get('/audit-logs')
      .then((response) => {
        if (isMounted) setLogs(response.data);
      })
      .catch((requestError) => {
        if (isMounted) setError(requestError.response?.data?.detail || 'Không thể tải nhật ký hệ thống.');
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false; };
  }, []);

  const columns: Column<AuditLog>[] = [
    {
      header: 'Thời gian',
      accessorKey: 'created_at',
      cell: (i) => <span className="text-xs text-slate-500">{formatDisplayDateTime(i.created_at, '—')}</span>,
    },
    {
      header: 'Người thực hiện',
      accessorKey: 'user_name',
      cell: (i) => <span className="font-semibold text-slate-800 dark:text-slate-200">{i.user_name || 'Hệ thống'}</span>,
    },
    {
      header: 'Hành động',
      accessorKey: 'action',
      cell: (i) => (
        <span className="rounded-lg bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700 dark:bg-blue-950/40 dark:text-blue-300">
          {getAuditActionLabel(i.action)}
        </span>
      ),
    },
    {
      header: 'Đối tượng',
      accessorKey: 'entity_type',
      cell: (i) => <span className="text-xs font-medium text-slate-600 dark:text-slate-400">{getAuditEntityLabel(i.entity_type)}</span>,
    },
    {
      header: 'Chi tiết',
      cell: (i) => (
        <pre className="max-w-xs truncate text-[11px] font-mono text-slate-500">
          {i.details ? JSON.stringify(i.details) : '—'}
        </pre>
      ),
    },
    {
      header: 'Địa chỉ IP',
      accessorKey: 'ip_address',
      cell: (i) => <span className="font-mono text-xs text-slate-400">{i.ip_address || '—'}</span>,
    },
  ];

  return (
    <div className="p-6 lg:p-8 space-y-6">
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2">
          <FileText className="w-7 h-7 text-blue-600" />
          Nhật ký hoạt động hệ thống
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Theo dõi các thao tác đăng nhập, quản lý tài khoản, điểm danh và hoạt động của người dùng trong hệ thống.
        </p>
      </div>

      {error && <p role="alert" className="flex items-center gap-2 text-sm text-red-700"><AlertCircle className="w-4 h-4" />{error}</p>}
      {loading ? <p className="text-sm text-slate-500">Đang tải nhật ký...</p> : <DataTable
        columns={columns}
        data={logs}
        searchPlaceholder="Tìm kiếm nhật ký theo người dùng, hành động..."
        searchFilter={(item, q) =>
          item.action.toLowerCase().includes(q.toLowerCase()) ||
          item.user_name.toLowerCase().includes(q.toLowerCase()) ||
          item.entity_type.toLowerCase().includes(q.toLowerCase())
        }
      />}
    </div>
  );
};

export default AuditLogsPage;
