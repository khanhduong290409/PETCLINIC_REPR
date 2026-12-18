// Định dạng ngày theo giờ địa phương thành chuỗi "YYYY-MM-DD".
// Không dùng toISOString() vì hàm đó đổi sang giờ UTC — ở Việt Nam (UTC+7),
// trước 7h sáng sẽ bị lùi về ngày hôm trước.
export function toLocalDateString(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}
