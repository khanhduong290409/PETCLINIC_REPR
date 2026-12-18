import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MailCheck } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { authApi } from '../api/authApi';
import { getHomePathAfterLogin } from '../utils/homePath';

const CODE_LENGTH = 6;
const RESEND_COOLDOWN_SECONDS = 60; // khớp với backend

interface EmailVerifyFormProps {
  email: string;
  backLabel: string;   // vd "Sửa thông tin đăng ký"
  onBack: () => void;  // quay lại form đăng ký / đăng nhập
}

// Bước nhập mã OTP 6 số — hiện ngay trong trang Đăng ký / Đăng nhập (thay cho form) khi email chưa xác minh.
// Backend đã gửi mã trước khi bước này hiện ra.
export default function EmailVerifyForm({ email, backLabel, onBack }: EmailVerifyFormProps) {
  const navigate = useNavigate();
  const { verifyEmail } = useAuth();

  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(RESEND_COOLDOWN_SECONDS);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setTimeout(() => setCooldown(cooldown - 1), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  // Chỉ nhận chữ số, tối đa 6 ký tự (dán cả "123 456" cũng được)
  const handleCodeChange = (value: string) => {
    setCode(value.replace(/\D/g, '').slice(0, CODE_LENGTH));
    setError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (code.length !== CODE_LENGTH) {
      setError(`Mã gồm ${CODE_LENGTH} chữ số`);
      return;
    }
    setSubmitting(true);
    setError('');
    const errorMessage = await verifyEmail(email, code);
    if (errorMessage) {
      setError(errorMessage);
      setSubmitting(false);
      return;
    }
    navigate(getHomePathAfterLogin());
  };

  const handleResend = async () => {
    setResending(true);
    setError('');
    setInfo('');
    try {
      const response = await authApi.resendCode(email);
      if (response.needsVerification) {
        setInfo(response.message);
        setCooldown(RESEND_COOLDOWN_SECONDS);
        setCode('');
      } else {
        setError(response.message);
      }
    } catch {
      setError('Lỗi kết nối server');
    } finally {
      setResending(false);
    }
  };

  let resendLabel = 'Gửi lại mã';
  if (resending) resendLabel = 'Đang gửi...';
  else if (cooldown > 0) resendLabel = `Gửi lại mã sau ${cooldown}s`;

  return (
    <div>
      <div className="mb-6 text-center lg:text-left">
        <div className="w-12 h-12 rounded-full bg-[#006699]/10 text-[#006699] flex items-center justify-center mb-4 mx-auto lg:mx-0">
          <MailCheck size={24} />
        </div>
        <h2 className="text-3xl font-extrabold text-[#006699] mb-2">Xác minh email</h2>
        <p className="text-slate-500 font-medium">
          Nhập mã {CODE_LENGTH} số đã gửi tới <span className="text-slate-700 font-semibold">{email}</span>. Mã có hiệu lực trong 10 phút.
        </p>
        <p className="text-xs text-slate-400 mt-1">Không thấy mail? Kiểm tra cả thư mục Spam.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <input
          value={code}
          onChange={(e) => handleCodeChange(e.target.value)}
          inputMode="numeric"
          autoComplete="one-time-code"
          autoFocus
          placeholder="••••••"
          className="w-full text-center text-3xl font-bold tracking-[0.5em] border border-slate-200 rounded-xl py-3 focus:outline-none focus:ring-2 focus:ring-[#006699]/20 focus:border-[#006699]"
        />

        {error && <p className="text-sm text-red-600 text-center font-medium">{error}</p>}
        {info && !error && <p className="text-sm text-emerald-600 text-center font-medium">{info}</p>}

        <button
          type="submit"
          disabled={submitting || code.length !== CODE_LENGTH}
          className="w-full bg-[#006699] hover:bg-[#004d73] text-white font-bold py-3.5 rounded-xl transition disabled:opacity-50"
        >
          {submitting ? 'Đang xác minh...' : 'Xác minh'}
        </button>
      </form>

      <div className="mt-5 flex items-center justify-between text-sm">
        <button
          type="button"
          onClick={onBack}
          className="text-slate-500 hover:text-slate-700 font-medium"
        >
          ← {backLabel}
        </button>
        <button
          type="button"
          onClick={handleResend}
          disabled={cooldown > 0 || resending}
          className="text-[#006699] font-bold hover:underline disabled:text-slate-400 disabled:no-underline"
        >
          {resendLabel}
        </button>
      </div>
    </div>
  );
}
