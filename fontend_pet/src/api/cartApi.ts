import type { Product } from '../types';
import { API_BASE_URL, getAuthHeaders } from './apiClient';

export interface CartResponse {
  id: number;
  userId: number;
  items: CartItemResponse[];
  totalItems: number;
  totalPrice: number;
}

export interface CartItemResponse {
  id: number;
  product: Product;
  quantity: number;
}

// Lỗi do server trả về (có câu thông báo để hiện cho người dùng)
export class CartApiError extends Error {}

// Đọc câu thông báo lỗi server gửi kèm ({ error: "..." }); không đọc được thì dùng câu mặc định
async function readErrorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const body = await response.json();
    if (body && typeof body.error === 'string' && body.error.trim() !== '') {
      return body.error;
    }
  } catch {
    // Phản hồi không phải JSON → dùng câu mặc định
  }
  return fallback;
}

export const cartApi = {
  async getCart(): Promise<CartResponse> {
    const response = await fetch(`${API_BASE_URL}/cart`, {
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error('Failed to fetch cart');
    return response.json();
  },

  async addItem(productId: number, quantity: number): Promise<CartResponse> {
    const response = await fetch(`${API_BASE_URL}/cart/items`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ productId, quantity }),
    });
    if (!response.ok) {
      throw new CartApiError(await readErrorMessage(response, 'Không thể thêm sản phẩm vào giỏ hàng'));
    }
    return response.json();
  },

  async updateQuantity(productId: number, quantity: number): Promise<CartResponse> {
    const response = await fetch(`${API_BASE_URL}/cart/items/${productId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ productId, quantity }),
    });
    if (!response.ok) {
      throw new CartApiError(await readErrorMessage(response, 'Không thể cập nhật số lượng'));
    }
    return response.json();
  },

  async removeItem(productId: number): Promise<CartResponse> {
    const response = await fetch(`${API_BASE_URL}/cart/items/${productId}`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error('Failed to remove item');
    return response.json();
  },

  async clearCart(): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/cart`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    });
    if (!response.ok) throw new Error('Failed to clear cart');
  },
};
