import { getToken, parseJwt } from '../api/apiClient';

// Trang đầu tiên của từng vai trò sau khi đăng nhập
export function getHomePathByRole(role: string): string {
  if (role === 'ADMIN') return '/admin/dashboard';
  if (role === 'DOCTOR') return '/doctor/appointments';
  return '/';
}

// Gọi ngay sau khi đăng nhập thành công: token đã lưu vào localStorage nhưng state user của React có thể chưa cập nhật
export function getHomePathAfterLogin(): string {
  const token = getToken();
  if (!token) return '/';
  const role = parseJwt(token).role as string;
  return getHomePathByRole(role);
}
