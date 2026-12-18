import { API_BASE_URL, getAuthHeaders, readErrorMessage } from './apiClient';
import type { PaymentLinkResponse } from './paymentApi';

export interface InvoiceItem {
  petName: string;
  itemType: 'SERVICE' | 'MEDICINE';
  name: string;
  quantity: number;
  unitPrice: number;
  amount: number;
}

export interface InvoiceResponse {
  id: number;
  invoiceNumber: string;
  bookingCode: string;
  customerName: string;
  customerPhone: string | null;
  items: InvoiceItem[];
  totalAmount: number;
  paymentStatus: 'PENDING' | 'PAID';
  paymentMethod: 'CASH' | 'QR' | null;
  createdAt: string;
  paidAt: string | null;
}

// Hóa đơn khám — tự lập khi lịch khám hoàn thành
export const invoiceApi = {
  // Khách: hóa đơn của một lượt khám
  async getByBookingCode(bookingCode: string): Promise<InvoiceResponse> {
    const response = await fetch(`${API_BASE_URL}/invoices/booking/${bookingCode}`, {
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error(await readErrorMessage(response, 'Không tải được hóa đơn'));
    return response.json();
  },

  // Khách: tạo mã QR chuyển khoản
  async createPayment(invoiceId: number): Promise<PaymentLinkResponse> {
    const response = await fetch(`${API_BASE_URL}/invoices/${invoiceId}/payment`, {
      method: 'POST',
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error(await readErrorMessage(response, 'Không tạo được mã QR'));
    return response.json();
  },

  async checkPaymentStatus(invoiceId: number): Promise<{ status: string }> {
    const response = await fetch(`${API_BASE_URL}/invoices/${invoiceId}/payment-status`, {
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error('Không kiểm tra được trạng thái');
    return response.json();
  },

  // Admin: tất cả hóa đơn
  async getAll(): Promise<InvoiceResponse[]> {
    const response = await fetch(`${API_BASE_URL}/admin/invoices`, {
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error(await readErrorMessage(response, 'Không tải được danh sách hóa đơn'));
    return response.json();
  },

  // Admin: khách trả tiền mặt tại quầy
  async markPaidByCash(invoiceId: number): Promise<InvoiceResponse> {
    const response = await fetch(`${API_BASE_URL}/admin/invoices/${invoiceId}/paid`, {
      method: 'PUT',
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error(await readErrorMessage(response, 'Không cập nhật được hóa đơn'));
    return response.json();
  },
};
