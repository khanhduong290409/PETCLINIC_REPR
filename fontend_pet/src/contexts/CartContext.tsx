import { createContext, useContext, useState, useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import type { CartItem, Product } from '../types';
import { cartApi, CartApiError } from '../api/cartApi';
import { useAuth } from './AuthContext';
import { useToast } from './ToastContext';

interface CartContextType {
  items: CartItem[];
  isOpen: boolean;
  totalItems: number;
  totalPrice: number;
  loading: boolean;
  loadingProductId: number | null;
  addItem: (product: Product, quantity?: number) => Promise<void>;
  removeItem: (productId: number) => Promise<void>;
  updateQuantity: (productId: number, quantity: number) => Promise<void>;
  toggleDrawer: () => void;
  closeDrawer: () => void;
  clearCart: () => void;
}

const CartContext = createContext<CartContextType | undefined>(undefined);

// Chờ người dùng ngừng bấm +/- bao lâu thì mới gửi số lượng lên server
const QUANTITY_SYNC_DELAY_MS = 400;

// Lỗi do server trả về thì hiện đúng câu của server, lỗi khác (mất mạng...) thì hiện câu mặc định
function getCartErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof CartApiError) {
    return error.message;
  }
  return fallback;
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<CartItem[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingProductId, setLoadingProductId] = useState<number | null>(null);

  const { user } = useAuth();
  const { showToast } = useToast();

  // Hẹn giờ gửi số lượng lên server, theo từng sản phẩm
  const quantityTimers = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());
  // Số lượng server đã xác nhận trước khi người dùng bấm +/-, theo từng sản phẩm
  const confirmedQuantities = useRef<Map<number, number>>(new Map());
  // Phiên bản của lần đổi số lượng mới nhất, để bỏ qua phản hồi API đã cũ
  const quantityVersions = useRef<Map<number, number>>(new Map());

  // Hủy các lần gửi đang chờ khi rời trang
  useEffect(() => {
    const timers = quantityTimers.current;
    return () => {
      timers.forEach(timer => clearTimeout(timer));
    };
  }, []);

  // Fetch cart khi user thay đổi (login/logout)
  useEffect(() => {
    if (user) {
      fetchCart();
    } else {
      // Nếu logout thì xóa giỏ hàng
      setItems([]);
    }
  }, [user]);

  // Fetch cart từ API
  const fetchCart = async () => {
    if (!user) return;

    try {
      setLoading(true);
      const response = await cartApi.getCart();

      // Convert response sang CartItem[]
      const cartItems: CartItem[] = response.items.map(item => ({
        product: item.product,
        quantity: item.quantity,
      }));

      setItems(cartItems);
    } catch (error) {
      console.error('Failed to fetch cart:', error);
    } finally {
      setLoading(false);
    }
  };

  // Tính tổng số lượng sản phẩm
  const totalItems = items.reduce((sum, item) => sum + item.quantity, 0);

  // Tính tổng tiền
  const totalPrice = items.reduce((sum, item) => sum + item.product.price * item.quantity, 0);

  // Thêm sản phẩm vào giỏ hàng (gọi API)
  const addItem = async (product: Product, quantity: number = 1) => {
    if (!user) {
      showToast('Vui lòng đăng nhập để thêm sản phẩm vào giỏ hàng', 'info');
      return;
    }

    try {
      setLoading(true);
      setLoadingProductId(product.id);
      const response = await cartApi.addItem(product.id, quantity);

      // Update state từ response
      const cartItems: CartItem[] = response.items.map(item => ({
        product: item.product,
        quantity: item.quantity,
      }));

      setItems(cartItems);
      showToast(`Đã thêm ${quantity} "${product.name}" vào giỏ hàng`, 'success');
    } catch (error) {
      console.error('Failed to add item:', error);
      showToast(getCartErrorMessage(error, 'Không thể thêm sản phẩm vào giỏ hàng'), 'error');
    } finally {
      setLoading(false);
      setLoadingProductId(null);
    }
  };

  // Xóa sản phẩm khỏi giỏ hàng — optimistic: xóa UI ngay, rollback nếu API lỗi
  const removeItem = async (productId: number) => {
    if (!user) return;

    // Bỏ lần cập nhật số lượng đang chờ của sản phẩm này, nếu có
    cancelPendingQuantity(productId);

    // Lưu lại để rollback nếu cần
    const previousItems = items;

    // Xóa ngay khỏi UI (không đợi API)
    setItems(prev => prev.filter(item => item.product.id !== productId));

    try {
      await cartApi.removeItem(productId);
    } catch (error) {
      console.error('Failed to remove item:', error);
      // Rollback nếu API lỗi
      setItems(previousItems);
      showToast('Không thể xóa sản phẩm', 'error');
    }
  };

  // Đặt số lượng của một sản phẩm trên UI, giữ nguyên các sản phẩm khác
  const setItemQuantity = (productId: number, quantity: number) => {
    setItems(prev => prev.map(item =>
      item.product.id === productId ? { ...item, quantity } : item
    ));
  };

  // Hủy lần đồng bộ số lượng đang chờ (dùng khi xóa sản phẩm khỏi giỏ)
  const cancelPendingQuantity = (productId: number) => {
    const timer = quantityTimers.current.get(productId);
    if (timer) {
      clearTimeout(timer);
    }
    quantityTimers.current.delete(productId);
    confirmedQuantities.current.delete(productId);
    // Tăng phiên bản để phản hồi API còn đang chạy bị bỏ qua
    const currentVersion = quantityVersions.current.get(productId) ?? 0;
    quantityVersions.current.set(productId, currentVersion + 1);
  };

  // Gửi số lượng cuối cùng lên server
  const syncQuantity = async (productId: number, quantity: number, version: number) => {
    quantityTimers.current.delete(productId);

    try {
      const response = await cartApi.updateQuantity(productId, quantity);

      // Người dùng đã bấm tiếp trong lúc chờ → bỏ qua phản hồi cũ này
      if (quantityVersions.current.get(productId) !== version) return;

      confirmedQuantities.current.delete(productId);
      const serverItem = response.items.find(item => item.product.id === productId);
      if (serverItem) {
        // Chỉ cập nhật sản phẩm này, để không ghi đè sản phẩm khác đang chờ đồng bộ
        setItems(prev => prev.map(item =>
          item.product.id === productId
            ? { product: serverItem.product, quantity: serverItem.quantity }
            : item
        ));
      }
    } catch (error) {
      console.error('Failed to update quantity:', error);
      if (quantityVersions.current.get(productId) !== version) return;

      // Trả về số lượng server đã xác nhận lần gần nhất
      const confirmedQuantity = confirmedQuantities.current.get(productId);
      confirmedQuantities.current.delete(productId);
      if (confirmedQuantity !== undefined) {
        setItemQuantity(productId, confirmedQuantity);
      }
      showToast(getCartErrorMessage(error, 'Không thể cập nhật số lượng'), 'error');
    }
  };

  // Cập nhật số lượng — đổi số trên UI ngay, nhưng chỉ gọi API sau khi người dùng ngừng bấm
  const updateQuantity = async (productId: number, quantity: number) => {
    if (!user) return;

    if (quantity <= 0) {
      await removeItem(productId);
      return;
    }

    const currentItem = items.find(item => item.product.id === productId);
    if (!currentItem) return;

    // Không cho vượt tồn kho, báo rõ số còn lại
    if (quantity > currentItem.product.stock) {
      showToast(`"${currentItem.product.name}" chỉ còn ${currentItem.product.stock} sản phẩm trong kho`, 'error');
      return;
    }

    // Ghi nhớ số lượng trước lần bấm đầu tiên, để trả lại nếu API lỗi
    if (!confirmedQuantities.current.has(productId)) {
      confirmedQuantities.current.set(productId, currentItem.quantity);
    }

    setItemQuantity(productId, quantity);

    const version = (quantityVersions.current.get(productId) ?? 0) + 1;
    quantityVersions.current.set(productId, version);

    // Bấm liên tục thì hủy lần gửi trước, chỉ gửi số lượng cuối cùng
    const oldTimer = quantityTimers.current.get(productId);
    if (oldTimer) {
      clearTimeout(oldTimer);
    }
    const timer = setTimeout(() => {
      syncQuantity(productId, quantity, version);
    }, QUANTITY_SYNC_DELAY_MS);
    quantityTimers.current.set(productId, timer);
  };

  // Toggle drawer
  const toggleDrawer = () => setIsOpen((prev) => !prev);

  // Đóng drawer
  const closeDrawer = () => setIsOpen(false);

  // Xóa toàn bộ giỏ hàng (dùng sau khi đặt hàng thành công)
  const clearCart = () => {
    // Đơn đã đặt xong: bỏ mọi lần cập nhật số lượng còn đang chờ
    const pendingProductIds = Array.from(quantityTimers.current.keys());
    pendingProductIds.forEach(productId => cancelPendingQuantity(productId));
    setItems([]);
  };

  return (
    <CartContext.Provider
      value={{
        items,
        isOpen,
        totalItems,
        totalPrice,
        loading,
        loadingProductId,
        addItem,
        removeItem,
        updateQuantity,
        toggleDrawer,
        closeDrawer,
        clearCart,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

// Hook để sử dụng CartContext
export function useCart() {
  const context = useContext(CartContext);
  if (!context) {
    throw new Error('useCart phải được dùng trong CartProvider');
  }
  return context;
}
