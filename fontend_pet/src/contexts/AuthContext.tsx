import { createContext, useContext, useState, useEffect } from 'react';
import type { ReactNode } from 'react';
import { authApi } from '../api/authApi';
import type { LoginRequest, RegisterRequest } from '../api/authApi';
import { parseJwt, isTokenExpired } from '../api/apiClient';

interface User {
  id: number;
  email: string;
  fullName: string;
  phone: string;
  role: string;
  avatarUrl?: string; // ảnh Google; rỗng với tài khoản đăng ký thường
}

// Kết quả đăng nhập / đăng ký: error = câu báo lỗi (null nếu ổn); needsVerification = phải sang trang nhập mã email
export interface AuthResult {
  error: string | null;
  needsVerification: boolean;
}

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (data: LoginRequest) => Promise<AuthResult>;
  register: (data: RegisterRequest) => Promise<AuthResult>;
  verifyEmail: (email: string, code: string) => Promise<string | null>; // trả câu báo lỗi, null = thành công
  logout: () => void;
  loginWithToken: (token: string) => void; // dùng cho đăng nhập Google
  updateUser: (fullName: string, phone: string) => void; // cập nhật profile
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Khi mount, kiểm tra token còn hạn không rồi mới restore session
  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token && !isTokenExpired(token)) {
      const savedUser = localStorage.getItem('user');
      if (savedUser) {
        setUser(JSON.parse(savedUser));
      }
    } else if (token) {
      // Token hết hạn → xóa session
      localStorage.removeItem('token');
      localStorage.removeItem('user');
    }
    setLoading(false);
  }, []);

  const saveSession = (userData: User, token: string) => {
    setUser(userData);
    localStorage.setItem('user', JSON.stringify(userData));
    localStorage.setItem('token', token);
  };

  const login = async (data: LoginRequest): Promise<AuthResult> => {
    try {
      const response = await authApi.login(data);
      if (response.needsVerification) {
        return { error: null, needsVerification: true };
      }
      if (response.id) {
        saveSession(
          { id: response.id, email: response.email, fullName: response.fullName, phone: response.phone, role: response.role, avatarUrl: response.avatarUrl ?? '' },
          response.token
        );
        return { error: null, needsVerification: false };
      }
      return { error: response.message, needsVerification: false };
    } catch {
      return { error: 'Lỗi kết nối server', needsVerification: false };
    }
  };

  // Đăng ký xong chưa đăng nhập: backend gửi mã về email, nhập đúng mã mới có token (verifyEmail)
  const register = async (data: RegisterRequest): Promise<AuthResult> => {
    try {
      const response = await authApi.register(data);
      if (response.needsVerification) {
        return { error: null, needsVerification: true };
      }
      return { error: response.message, needsVerification: false };
    } catch {
      return { error: 'Lỗi kết nối server', needsVerification: false };
    }
  };

  const verifyEmail = async (email: string, code: string): Promise<string | null> => {
    try {
      const response = await authApi.verifyEmail(email, code);
      if (response.id) {
        saveSession(
          { id: response.id, email: response.email, fullName: response.fullName, phone: response.phone, role: response.role, avatarUrl: response.avatarUrl ?? '' },
          response.token
        );
        return null;
      }
      return response.message;
    } catch {
      return 'Lỗi kết nối server';
    }
  };

  const logout = () => {
    setUser(null);
    localStorage.removeItem('user');
    localStorage.removeItem('token');
  };

  const updateUser = (fullName: string, phone: string) => {
    if (!user) return;
    const updated = { ...user, fullName, phone };
    setUser(updated);
    localStorage.setItem('user', JSON.stringify(updated));
  };

  // Đăng nhập bằng Google — nhận JWT token, decode để lấy user info
  const loginWithToken = (token: string) => {
    const payload = parseJwt(token);
    const userData: User = {
      id: payload.userId as number,
      email: payload.sub as string,
      fullName: payload.fullName as string,
      // Token cũ (trước khi backend thêm claim phone) không có → coi như chưa có SĐT
      phone: (payload.phone as string | undefined) || '',
      role: payload.role as string,
      // Token cũ (trước khi backend thêm claim avatarUrl) không có → hiện icon
      avatarUrl: (payload.avatarUrl as string | undefined) || '',
    };
    saveSession(userData, token);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, verifyEmail, logout, loginWithToken, updateUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth phải được dùng trong AuthProvider');
  }
  return context;
}
