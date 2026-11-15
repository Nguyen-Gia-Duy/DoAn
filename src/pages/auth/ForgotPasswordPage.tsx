import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle, KeyRound, Mail } from 'lucide-react';
import api from '../../services/api';
import UniversityBrand from '../../components/UniversityBrand';

const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRequestOtp = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);

    try {
      const response = await api.post('/auth/forgot-password', { email: email.trim() });
      setOtpSent(true);
      setSuccess(response.data?.message || 'Mã OTP đã được gửi tới email của bạn.');
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể gửi mã OTP. Vui lòng thử lại.');
    } finally {
      setLoading(false);
    }
  };

  const handleResetPassword = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);

    try {
      const response = await api.post('/auth/reset-password', {
        email: email.trim(),
        otp_code: otpCode,
        new_password: newPassword,
      });
      setSuccess(response.data?.message || 'Đặt lại mật khẩu thành công.');
      setOtpCode('');
      setNewPassword('');
    } catch (requestError: any) {
      setError(requestError.response?.data?.detail || 'Không thể đặt lại mật khẩu. Vui lòng kiểm tra OTP.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-slate-50 dark:bg-slate-950 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-xl px-4 flex justify-center mb-6">
        <UniversityBrand variant="hero" />
      </div>

      <div className="sm:mx-auto sm:w-full sm:max-w-md px-4 sm:px-0">
        <Link
          to="/login"
          className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 mb-5 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" /> Quay lại đăng nhập
        </Link>
        <div className="bg-white dark:bg-slate-900 py-8 px-6 sm:px-10 shadow-xl shadow-slate-200/50 dark:shadow-none border border-slate-200/80 dark:border-slate-800 rounded-3xl">
          <div className="flex justify-center mb-4">
            <div className="w-12 h-12 rounded-2xl bg-blue-100 dark:bg-blue-900/60 text-blue-600 dark:text-blue-400 flex items-center justify-center">
              {otpSent ? <KeyRound className="w-6 h-6" /> : <Mail className="w-6 h-6" />}
            </div>
          </div>
          <h1 className="text-center text-2xl font-extrabold text-slate-900 dark:text-white">
            {otpSent ? 'Đặt lại mật khẩu' : 'Quên mật khẩu'}
          </h1>

          {error && (
            <div role="alert" className="mt-5 p-3.5 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900/60 text-red-700 dark:text-red-300 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}
          {success && (
            <div role="status" className="mt-5 p-3.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 text-emerald-700 dark:text-emerald-300 text-xs flex items-center gap-2">
              <CheckCircle className="w-4 h-4 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          {!otpSent ? (
            <form className="mt-6 space-y-4" onSubmit={handleRequestOtp}>
              <div>
                <label htmlFor="reset-email" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Email tài khoản
                </label>
                <input
                  id="reset-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  className="mt-1.5 w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 px-4 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-sm font-bold transition-colors disabled:opacity-50"
              >
                {loading ? 'Đang gửi...' : 'Gửi mã OTP'}
              </button>
            </form>
          ) : (
            <form className="mt-6 space-y-4" onSubmit={handleResetPassword}>
              <div>
                <label htmlFor="reset-otp" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Mã OTP 6 chữ số
                </label>
                <input
                  id="reset-otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  required
                  value={otpCode}
                  onChange={(event) => setOtpCode(event.target.value.replace(/\D/g, ''))}
                  className="mt-1.5 w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
                />
              </div>
              <div>
                <label htmlFor="new-password" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Mật khẩu mới
                </label>
                <input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  minLength={6}
                  required
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  className="mt-1.5 w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
                />
              </div>
              <button
                type="submit"
                disabled={loading || otpCode.length !== 6 || newPassword.length < 6}
                className="w-full py-3 px-4 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-sm font-bold transition-colors disabled:opacity-50"
              >
                {loading ? 'Đang cập nhật...' : 'Đặt lại mật khẩu'}
              </button>
            </form>
          )}

          {success?.startsWith('Đặt lại mật khẩu thành công') && (
            <Link to="/login" className="mt-5 block text-center text-sm font-semibold text-blue-600 dark:text-blue-400 hover:underline">
              Đăng nhập với mật khẩu mới
            </Link>
          )}
        </div>
      </div>
    </main>
  );
};

export default ForgotPasswordPage;