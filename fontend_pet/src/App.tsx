import { createBrowserRouter, RouterProvider } from "react-router-dom";
import Layout from "./components/layout/Layout";
import Home from "./pages/Home";
import Products from "./pages/Products";
import ProductDetail from "./pages/ProductDetail";
import Checkout from "./pages/Checkout";
import Orders from "./pages/Orders";
import OrderDetail from "./pages/OrderDetail";
import MyPets from "./pages/MyPets";
import PetMedicalRecords from "./pages/PetMedicalRecords";
import AppointmentMedicalRecords from "./pages/AppointmentMedicalRecords";
import BookAppointment from "./pages/BookAppointment";
import MyAppointments from "./pages/MyAppointments";
import AdminAppointments from "./pages/admin/AdminAppointments";
import AdminProducts from "./pages/admin/AdminProducts";
import AdminInvoices from "./pages/admin/AdminInvoices";
import AdminServices from "./pages/admin/AdminServices";
import AdminUsers from "./pages/admin/AdminUsers";
import AdminOrders from "./pages/admin/AdminOrders";
import AdminDashboard from "./pages/admin/AdminDashboard";
import AdminTimeSlots from "./pages/admin/AdminTimeSlots";
import DoctorAppointments from "./pages/doctor/DoctorAppointments";
import MedicalRecord from "./pages/doctor/MedicalRecord";
import Login from "./pages/Login";
import Register from "./pages/Register";
import OAuth2Callback from "./pages/OAuth2Callback";
import Profile from "./pages/Profile";
import AiDiagnosis from "./pages/AiDiagnosis";
import { CartProvider } from "./contexts/CartContext";
import { AuthProvider } from "./contexts/AuthContext";
import { ToastProvider } from "./contexts/ToastContext";
import { NotificationProvider } from "./contexts/NotificationContext";
import "./index.css"
import ProtectedRoute from "./components/ProtectedRoute";

const router = createBrowserRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Home /> },
      { path: "products", element: <Products key="shop" /> },
      { path: "medicines", element: <Products key="medicine" mode="medicine" /> },
      { path: "products/:id", element: <ProductDetail /> },
      { path: "checkout", element: <Checkout /> },
      { path: "orders", element: <Orders /> },//lich su don hang
      { path: "orders/:id", element: <OrderDetail /> },
      { path: "my-pets", element: <MyPets /> },
      { path: "my-pets/:petId/records", element: <PetMedicalRecords /> },
      { path: "book-appointment", element: <BookAppointment /> },
      { path: "appointments", element: <MyAppointments /> },
      { path: "appointments/:bookingCode/records", element: <AppointmentMedicalRecords /> },
      { path: "profile", element: <Profile /> },
      // Chẩn đoán AI — bắt buộc đăng nhập (QĐ-15). Bác sĩ dùng trang riêng có đủ ô chỉ số (QĐ-18)
      { path: "ai-diagnosis", element: (
        <ProtectedRoute allowedRoles={['USER', 'ADMIN']}>
          <AiDiagnosis forDoctor={false} />
        </ProtectedRoute>
      ) },
      { path: "admin/appointments", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminAppointments />
        </ProtectedRoute>
      ) },
      { path: "admin/time-slots", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminTimeSlots />
        </ProtectedRoute>
      ) },
      { path: "admin/products", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminProducts key="shop" />
        </ProtectedRoute>
      ) },
      { path: "admin/medicines", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminProducts key="medicine" mode="medicine" />
        </ProtectedRoute>
      ) },
      { path: "admin/services", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminServices />
        </ProtectedRoute>
      ) },
      { path: "admin/users", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminUsers />
        </ProtectedRoute>
      ) },
      { path: "admin/orders", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminOrders />
        </ProtectedRoute>
      ) },
      { path: "admin/invoices", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminInvoices />
        </ProtectedRoute>
      ) },
      { path: "admin/dashboard", element: (
        <ProtectedRoute allowedRoles={['ADMIN']}>
          <AdminDashboard />
        </ProtectedRoute>
      ) },
      { path: "doctor/appointments", element: (
        <ProtectedRoute allowedRoles={['DOCTOR']}>
          <DoctorAppointments />
        </ProtectedRoute>
      ) },
      { path: "doctor/ai-diagnosis", element: (
        <ProtectedRoute allowedRoles={['DOCTOR']}>
          <AiDiagnosis forDoctor />
        </ProtectedRoute>
      ) },
      { path: "doctor/medicines", element: (
        <ProtectedRoute allowedRoles={['DOCTOR']}>
          <AdminProducts key="doctor-medicine" mode="medicine" readOnly />
        </ProtectedRoute>
      ) },
      { path: "doctor/profile", element: (
        <ProtectedRoute allowedRoles={['DOCTOR']}>
          <Profile />
        </ProtectedRoute>
      ) },
      { path: "doctor/medical/:bookingCode", element:
      (
        <ProtectedRoute allowedRoles={['DOCTOR']}>
          <MedicalRecord />
        </ProtectedRoute>
      ) },
      { path: "about", element: <Home /> },
      { path: "services", element: <Home /> },
      { path: "*", element: <div className="p-12 text-center">404 — Trang không tồn tại</div> },
    ],
  },
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  { path: "/oauth2/callback", element: <OAuth2Callback /> },
]);

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <NotificationProvider>
          <CartProvider>
            <RouterProvider router={router} />
          </CartProvider>
        </NotificationProvider>
      </AuthProvider>
    </ToastProvider>
  );
}
