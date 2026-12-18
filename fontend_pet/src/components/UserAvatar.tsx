import { useState } from 'react';
import { User } from 'lucide-react';

interface UserAvatarProps {
  avatarUrl?: string | null; // ảnh Google; rỗng = tài khoản đăng ký thường
  name?: string;
  sizeClass?: string;        // vd 'w-9 h-9'
  iconSize?: number;
  className?: string;        // viền / bóng thêm
}

// Đăng nhập Google → ảnh đại diện Google; tài khoản thường (hoặc ảnh lỗi) → icon người dùng
export default function UserAvatar({
  avatarUrl,
  name = '',
  sizeClass = 'w-9 h-9',
  iconSize = 18,
  className = '',
}: UserAvatarProps) {
  const [imageFailed, setImageFailed] = useState(false);
  const hasImage = Boolean(avatarUrl) && !imageFailed;

  if (hasImage) {
    return (
      <img
        src={avatarUrl as string}
        alt={name}
        // Ảnh Google (lh3.googleusercontent.com) hay bị chặn khi có Referer → không gửi Referer
        referrerPolicy="no-referrer"
        onError={() => setImageFailed(true)}
        className={`${sizeClass} rounded-full object-cover shrink-0 bg-gray-100 ${className}`}
      />
    );
  }

  return (
    <div className={`${sizeClass} rounded-full bg-gray-100 text-gray-400 flex items-center justify-center shrink-0 ${className}`}>
      <User size={iconSize} />
    </div>
  );
}
