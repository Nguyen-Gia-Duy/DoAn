import React, { FormEvent, useEffect, useState } from 'react';
import axios from 'axios';
import { AlertCircle, UserRound } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';

interface AccountProfile {
  email: string;
  full_name: string;
  phone: string | null;
  account_status: string;
  roles: string[];
  student_code: string | null;
  department_name: string | null;
  administrative_class_name: string | null;
}

interface FaceProfileStatus {
  registered: boolean;
  profile: {
    id: number;
    status: string;
    created_at: string;
  } | null;
}

const errorMessage = (error: unknown) =>
  axios.isAxiosError(error)
    ? error.response?.data?.detail || 'Không thể thực hiện thao tác.'
    : 'Không thể thực hiện thao tác.';

export const AccountPage: React.FC = () => {
  const navigate = useNavigate();
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [faceStatus, setFaceStatus] = useState<FaceProfileStatus | null>(null);
  const [faceStatusLoading, setFaceStatusLoading] = useState(false);
  const [faceStatusError, setFaceStatusError] = useState<string | null>(null);
  const [phone, setPhone] = useState('');
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.get<AccountProfile>('/auth/me')
      .then(({ data }) => {
        if (!active) return;
        setProfile(data);
        setPhone(data.phone || '');
        if (data.roles.includes('STUDENT')) {
          setFaceStatusLoading(true);
          api.get<FaceProfileStatus>('/face-profiles/status')
            .then(({ data: status }) => {
              if (active) setFaceStatus(status);
            })
            .catch((requestError: unknown) => {
              if (active) setFaceStatusError(errorMessage(requestError));
            })
            .finally(() => {
              if (active) setFaceStatusLoading(false);
            });
        }
      })
      .catch((requestError: unknown) => {
        if (active) setError(errorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const saveProfile = async (event: FormEvent) => {
    event.preventDefault();
    setSavingProfile(true);
    setError(null);
    setMessage(null);
    try {
      const { data } = await api.patch('/auth/me/profile', { phone: phone || null });
      setProfile((current) => current ? { ...current, phone: data.phone } : current);
      setMessage(data.message);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSavingProfile(false);
    }
  };

  const changePassword = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (newPassword !== confirmPassword) {
      setError('Mật khẩu xác nhận không khớp.');
      return;
    }
    setSavingPassword(true);
    try {
      const { data } = await api.post('/auth/change-password', {
        old_password: oldPassword,
        new_password: newPassword,
      });
      setMessage(data.message);
      setOldPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSavingPassword(false);
    }
  };

  if (loading) return <div className="p-8 text-sm text-slate-500">Đang tải hồ sơ...</div>;
  if (!profile) return <div role="alert" className="m-8 text-sm text-red-700">{error || 'Không có dữ liệu hồ sơ.'}</div>;

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6 lg:p-8">
      <header>
        <h1 className="flex items-center gap-2 text-2xl font-black"><UserRound className="h-6 w-6 text-blue-600" />Hồ sơ và tài khoản</h1>
      </header>

      {(error || message) && (
        <div role={error ? 'alert' : 'status'} className={`rounded-xl p-3 text-sm ${error ? 'bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-200' : 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-200'}`}>
          {error ? <AlertCircle className="mr-2 inline h-4 w-4" /> : null}{error || message}
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="mb-4 font-bold">Thông tin cá nhân</h2>
        <dl className="grid gap-4 sm:grid-cols-2">
          <div><dt className="text-xs text-slate-500">Họ tên</dt><dd className="mt-1 font-semibold">{profile.full_name}</dd></div>
          <div><dt className="text-xs text-slate-500">Email</dt><dd className="mt-1 font-semibold">{profile.email}</dd></div>
          <div><dt className="text-xs text-slate-500">MSSV</dt><dd className="mt-1 font-semibold">{profile.student_code || '—'}</dd></div>
          <div><dt className="text-xs text-slate-500">Khoa</dt><dd className="mt-1 font-semibold">{profile.department_name || '—'}</dd></div>
          <div><dt className="text-xs text-slate-500">Lớp hành chính</dt><dd className="mt-1 font-semibold">{profile.administrative_class_name || '—'}</dd></div>
          <div><dt className="text-xs text-slate-500">Trạng thái tài khoản</dt><dd className="mt-1 font-semibold">{profile.account_status}</dd></div>
        </dl>
        <form onSubmit={saveProfile} className="mt-6 space-y-3">
          <label className="block text-sm font-medium" htmlFor="account-phone">Số điện thoại liên hệ</label>
          <input id="account-phone" value={phone} onChange={(event) => setPhone(event.target.value)} maxLength={32} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950" />
          <button disabled={savingProfile} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
            {savingProfile ? 'Đang lưu...' : 'Cập nhật số điện thoại'}
          </button>
        </form>
      </section>

      {profile.roles.includes('STUDENT') && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="font-bold">Quản lý khuôn mặt</h2>
          <p className="mt-2 text-sm text-slate-500">
            Trạng thái:{' '}
            <strong className="text-slate-800 dark:text-slate-200">
              {faceStatusLoading
                ? 'Đang kiểm tra...'
                : faceStatusError
                  ? 'Không thể tải trạng thái'
                  : faceStatus?.registered
                    ? 'Đã đăng ký và đang hoạt động'
                    : faceStatus?.profile?.status === 'REVOKED'
                      ? 'Đã thu hồi'
                      : faceStatus?.profile?.status === 'RE_ENROLLMENT_REQUIRED'
                        ? 'Cần đăng ký/cập nhật lại'
                        : 'Chưa đăng ký'}
            </strong>
          </p>
          {faceStatusError && <p role="alert" className="mt-2 text-sm text-red-600">{faceStatusError}</p>}
          <button
            type="button"
            disabled={faceStatusLoading || !!faceStatusError}
            onClick={() => navigate(
              faceStatus?.profile
                ? '/student/register-face?mode=update'
                : '/student/register-face'
            )}
            className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {faceStatus?.profile ? 'Cập nhật khuôn mặt' : 'Đăng ký khuôn mặt'}
          </button>
        </section>
      )}

      <form onSubmit={changePassword} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-bold">Đổi mật khẩu</h2>
        <label className="block text-sm font-medium">Mật khẩu hiện tại<input required type="password" autoComplete="current-password" value={oldPassword} onChange={(event) => setOldPassword(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950" /></label>
        <label className="block text-sm font-medium">Mật khẩu mới<input required minLength={6} type="password" autoComplete="new-password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950" /></label>
        <label className="block text-sm font-medium">Xác nhận mật khẩu mới<input required minLength={6} type="password" autoComplete="new-password" value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-950" /></label>
        <button disabled={savingPassword} className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white dark:bg-slate-700 disabled:opacity-60">
          {savingPassword ? 'Đang đổi...' : 'Đổi mật khẩu'}
        </button>
      </form>
    </div>
  );
};

export default AccountPage;
