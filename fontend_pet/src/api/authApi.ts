// Auth API calls
import { API_BASE_URL } from './apiClient';

export interface AuthResponse {
  id: number | null;
  email: string;
  fullName: string;
  phone: string;
  role: string;
  avatarUrl: string | null;   // ảnh Google, null với tài khoản đăng ký thường
  token: string;
  message: string;
  needsVerification?: boolean; // true = chưa xác minh email → sang trang nhập mã
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  fullName: string;
  phone: string;
}

export const authApi = {
  async login(data: LoginRequest): Promise<AuthResponse> {
    const response = await fetch(`${API_BASE_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  async register(data: RegisterRequest): Promise<AuthResponse> {
    const response = await fetch(`${API_BASE_URL}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  // Nhập mã OTP 6 số — đúng mã thì backend trả token như đăng nhập
  async verifyEmail(email: string, code: string): Promise<AuthResponse> {
    const response = await fetch(`${API_BASE_URL}/auth/verify-email`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, code }),
    });
    return response.json();
  },

  async resendCode(email: string): Promise<AuthResponse> {
    const response = await fetch(`${API_BASE_URL}/auth/resend-code`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    });
    return response.json();
  },
};
