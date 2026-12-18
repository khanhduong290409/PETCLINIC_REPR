import { Pill, Stethoscope } from 'lucide-react';
import type { InvoiceItem, InvoiceResponse } from '../api/invoiceApi';

function formatMoney(value: number): string {
  return Number(value).toLocaleString('vi-VN') + 'đ';
}

function formatDateTime(value: string | null): string {
  if (!value) return '';
  return new Date(value).toLocaleString('vi-VN', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

// Gom các dòng theo tên pet, giữ thứ tự xuất hiện
function groupByPet(items: InvoiceItem[]): { petName: string; items: InvoiceItem[] }[] {
  const groups: { petName: string; items: InvoiceItem[] }[] = [];
  for (const item of items) {
    let group = groups.find((g) => g.petName === item.petName);
    if (!group) {
      group = { petName: item.petName, items: [] };
      groups.push(group);
    }
    group.items.push(item);
  }
  return groups;
}

// Bảng chi tiết hóa đơn khám — dùng chung cho khách (Lịch khám của tôi) và admin (Hóa đơn)
export default function InvoiceDetail({ invoice }: { invoice: InvoiceResponse }) {
  const isPaid = invoice.paymentStatus === 'PAID';
  let paymentMethodLabel = '';
  if (invoice.paymentMethod === 'CASH') paymentMethodLabel = 'Tiền mặt';
  if (invoice.paymentMethod === 'QR') paymentMethodLabel = 'Chuyển khoản QR';

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2 text-sm">
        <div>
          <p className="font-bold text-gray-800 font-mono">{invoice.invoiceNumber}</p>
          <p className="text-gray-500">Lịch khám #{invoice.bookingCode}</p>
          <p className="text-gray-500">Lập lúc {formatDateTime(invoice.createdAt)}</p>
        </div>
        {isPaid ? (
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700 ring-1 ring-emerald-200">
            Đã thanh toán · {paymentMethodLabel}
          </span>
        ) : (
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-700 ring-1 ring-amber-200">
            Chưa thanh toán
          </span>
        )}
      </div>

      <div className="space-y-3">
        {groupByPet(invoice.items).map((group) => (
          <div key={group.petName} className="ring-1 ring-gray-100 rounded-xl overflow-hidden">
            <p className="px-3 py-2 bg-gray-50 text-sm font-semibold text-gray-700">{group.petName}</p>
            <table className="w-full text-sm">
              <tbody>
                {group.items.map((item, index) => (
                  <tr key={index} className="border-t border-gray-100">
                    <td className="px-3 py-2">
                      <span className="inline-flex items-center gap-1.5">
                        {item.itemType === 'SERVICE' ? (
                          <Stethoscope size={13} className="text-sky-500 shrink-0" />
                        ) : (
                          <Pill size={13} className="text-violet-500 shrink-0" />
                        )}
                        {item.name}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right text-gray-500 whitespace-nowrap">
                      {item.quantity} × {formatMoney(item.unitPrice)}
                    </td>
                    <td className="px-3 py-2 text-right font-semibold text-gray-800 whitespace-nowrap">
                      {formatMoney(item.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>

      <div className="flex items-center justify-between pt-3 border-t border-gray-200">
        <span className="font-semibold text-gray-700">Tổng cộng</span>
        <span className="text-xl font-bold text-rose-600">{formatMoney(invoice.totalAmount)}</span>
      </div>
      {isPaid && invoice.paidAt && (
        <p className="text-xs text-gray-500 text-right">Thanh toán lúc {formatDateTime(invoice.paidAt)}</p>
      )}
    </div>
  );
}
