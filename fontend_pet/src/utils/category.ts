// Danh mục sản phẩm — nguồn nhãn duy nhất cho toàn bộ frontend

// Thuốc bán tự do: hiện ở trang /medicines, khách mua được
export const CATEGORY_MEDICINE = "medicine";
// Thuốc kê đơn: không hiện cho khách, chỉ admin quản lý và bác sĩ kê khi khám
export const CATEGORY_PRESCRIPTION = "prescription";

export const CATEGORY_NAMES: Record<string, string> = {
  food: "Thức ăn",
  accessories: "Phụ kiện",
  grooming: "Làm đẹp",
  toys: "Đồ chơi",
  medicine: "Thuốc & Y tế",
  prescription: "Thuốc kê đơn",
};

// Lấy tên hiển thị của category
export function getCategoryName(category: string): string {
  return CATEGORY_NAMES[category] || category;
}

// Thuốc (cả bán tự do lẫn kê đơn)
export function isMedicineCategory(category: string): boolean {
  return category === CATEGORY_MEDICINE || category === CATEGORY_PRESCRIPTION;
}
