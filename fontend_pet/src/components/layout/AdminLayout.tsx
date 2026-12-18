import { Outlet, NavLink, Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import {
  LayoutDashboard,
  CalendarDays,
  Clock,
  ShoppingBag,
  Users,
  Package,
  Pill,
  Stethoscope,
  LogOut,
  Menu,
  X,
  Bell,
  Brain,
  UserCircle,
  Receipt,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import logoUrl from "../../assets/pawcare-logo.png";
import { useAuth } from "../../contexts/AuthContext";
import NotificationBell from "../NotificationBell";
import UserAvatar from "../UserAvatar";

export type PanelType = "admin" | "doctor";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

interface PanelConfig {
  label: string;          // dòng nhỏ dưới logo
  homePath: string;       // bấm logo thì về đây
  navItems: NavItem[];
}

// Một layout sidebar dùng chung cho admin và bác sĩ — mỗi bên chỉ khác menu
const PANEL_CONFIGS: Record<PanelType, PanelConfig> = {
  admin: {
    label: "Admin Panel",
    homePath: "/admin/dashboard",
    navItems: [
      { to: "/admin/dashboard", label: "Tổng quan", icon: LayoutDashboard },
      { to: "/admin/appointments", label: "Lịch khám", icon: CalendarDays },
      { to: "/admin/time-slots", label: "Khung giờ", icon: Clock },
      { to: "/admin/orders", label: "Đơn hàng", icon: ShoppingBag },
      { to: "/admin/invoices", label: "Hóa đơn khám", icon: Receipt },
      { to: "/admin/users", label: "Người dùng", icon: Users },
      { to: "/admin/products", label: "Sản phẩm", icon: Package },
      { to: "/admin/medicines", label: "Danh mục thuốc", icon: Pill },
      { to: "/admin/services", label: "Dịch vụ", icon: Stethoscope },
    ],
  },
  doctor: {
    label: "Bác sĩ",
    homePath: "/doctor/appointments",
    navItems: [
      { to: "/doctor/appointments", label: "Lịch khám", icon: CalendarDays },
      { to: "/doctor/ai-diagnosis", label: "AI chẩn đoán", icon: Brain },
      { to: "/doctor/medicines", label: "Danh mục thuốc", icon: Pill },
      { to: "/doctor/profile", label: "Hồ sơ cá nhân", icon: UserCircle },
    ],
  },
};

// Tách ra module-level để tránh re-create mỗi render của AdminLayout
function SidebarContent({
  config,
  onItemClick,
  onLogout,
}: {
  config: PanelConfig;
  onItemClick?: () => void;
  onLogout: () => void;
}) {
  return (
    <>
      {/* Logo */}
      <div className="h-16 flex items-center px-5 border-b border-gray-100 shrink-0">
        <Link
          to={config.homePath}
          className="flex items-center gap-2.5"
          onClick={onItemClick}
        >
          <img src={logoUrl} className="h-9 w-auto" alt="PawCare" />
          <div className="leading-tight">
            <p className="font-bold text-sky-900 text-sm">PawCare</p>
            <p className="text-[10px] uppercase tracking-wider text-gray-400 font-semibold">
              {config.label}
            </p>
          </div>
        </Link>
      </div>

      {/* Nav items */}
      <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-0.5">
        <p className="text-[10px] uppercase tracking-wider text-gray-400 font-bold px-3 mb-2">
          Quản lý
        </p>
        {config.navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={onItemClick}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? "bg-sky-50 text-sky-700 ring-1 ring-sky-100 shadow-sm"
                    : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
                }`
              }
            >
              <Icon size={18} />
              {item.label}
            </NavLink>
          );
        })}
      </nav>

      {/* Footer: đăng xuất */}
      <div className="px-3 pb-4 space-y-0.5 border-t border-gray-100 pt-3 shrink-0">
        <button
          onClick={onLogout}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-rose-600 hover:bg-rose-50 transition"
        >
          <LogOut size={16} />
          Đăng xuất
        </button>
      </div>
    </>
  );
}

export default function AdminLayout({ panel = "admin" }: { panel?: PanelType }) {
  const config = PANEL_CONFIGS[panel];
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Sidebar desktop */}
      <aside className="hidden md:flex w-60 bg-white border-r border-gray-200 flex-col fixed inset-y-0 left-0 z-30">
        <SidebarContent config={config} onLogout={handleLogout} />
      </aside>

      {/* Sidebar mobile (drawer) */}
      {mobileOpen && (
        <>
          <div
            className="fixed inset-0 bg-black/40 z-40 md:hidden"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-60 bg-white flex flex-col md:hidden shadow-xl">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-3 right-3 p-1.5 hover:bg-gray-100 rounded-lg z-10"
              aria-label="Đóng menu"
            >
              <X size={18} />
            </button>
            <SidebarContent
              config={config}
              onItemClick={() => setMobileOpen(false)}
              onLogout={handleLogout}
            />
          </aside>
        </>
      )}

      {/* Main wrapper */}
      <div className="md:ml-60 min-h-screen flex flex-col">
        {/* Topbar */}
        <header className="h-16 bg-white border-b border-gray-200 px-4 md:px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="md:hidden p-2 hover:bg-gray-100 rounded-lg text-gray-600"
              aria-label="Mở menu"
            >
              <Menu size={20} />
            </button>
            <p className="text-sm text-gray-500 hidden sm:block">
              Chào mừng quay lại, <span className="font-semibold text-gray-800">{user?.fullName}</span>
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {/* Bác sĩ nhận thông báo lịch khám thật; admin chưa có thông báo nên chỉ là icon */}
            {panel === "doctor" ? (
              <NotificationBell variant="light" />
            ) : (
              <button
                className="p-2 hover:bg-gray-100 rounded-lg text-gray-500 relative"
                aria-label="Thông báo"
              >
                <Bell size={18} />
              </button>
            )}
            <div className="h-6 w-px bg-gray-200 mx-1" />
            <div className="flex items-center gap-2.5 px-2 py-1 rounded-lg">
              <UserAvatar
                avatarUrl={user?.avatarUrl}
                name={user?.fullName}
                className="ring-2 ring-white shadow-sm"
              />
              <div className="hidden md:block min-w-0">
                <p className="text-sm font-semibold text-gray-800 truncate max-w-36">
                  {user?.fullName}
                </p>
                <p className="text-[10px] uppercase tracking-wide text-sky-600 font-bold">
                  {panel === "doctor" ? "Bác sĩ" : user?.role}
                </p>
              </div>
            </div>
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
