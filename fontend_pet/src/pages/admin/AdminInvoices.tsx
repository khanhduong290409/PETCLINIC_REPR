import { useEffect, useState } from 'react';
import { Banknote, Eye, Receipt, Search, X } from 'lucide-react';
import { invoiceApi, type InvoiceResponse } from '../../api/invoiceApi';
import { useToast } from '../../contexts/ToastContext';
import ConfirmModal from '../../components/ConfirmModal';
import InvoiceDetail from '../../components/InvoiceDetail';

type FilterKey = 'ALL' | 'PENDING' | 'PAID';

function formatMoney(value: number): string {
  return Number(value).toLocaleString('vi-VN') + 'đ';
}

function PaymentStatusBadge({ invoice }: { invoice: InvoiceResponse }) {
  if (invoice.paymentStatus === 'PENDING') {
    return (
      <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-700">
        Chưa thanh toán
      </span>
    );
  }
  // Tiền mặt là mặc định nên không ghi; chỉ ghi chú khi khách chuyển khoản QR
  let methodLabel = '';
  if (invoice.paymentMethod === 'QR') methodLabel = ' (QR)';
  return (
    <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700">
      Đã thanh toán{methodLabel}
    </span>
  );
}

// Hóa đơn khám — tự lập khi lịch khám hoàn thành. Admin xem và xác nhận khách trả tiền mặt tại quầy.
export default function AdminInvoices() {
  const { showToast } = useToast();
  const [invoices, setInvoices] = useState<InvoiceResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<FilterKey>('ALL');
  const [search, setSearch] = useState('');
  const [viewing, setViewing] = useState<InvoiceResponse | null>(null);
  const [cashTarget, setCashTarget] = useState<InvoiceResponse | null>(null);
  const [markingPaid, setMarkingPaid] = useState(false);

  const loadInvoices = async () => {
    try {
      setLoading(true);
      setInvoices(await invoiceApi.getAll());
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không tải được danh sách hóa đơn', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInvoices();
  }, []);

  const handleMarkPaid = async () => {
    if (!cashTarget) return;
    try {
      setMarkingPaid(true);
      const updated = await invoiceApi.markPaidByCash(cashTarget.id);
      setInvoices((prev) => prev.map((inv) => (inv.id === updated.id ? updated : inv)));
      if (viewing && viewing.id === updated.id) {
        setViewing(updated);
      }
      showToast(`Đã thu tiền hóa đơn ${updated.invoiceNumber}`);
      setCashTarget(null);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không cập nhật được hóa đơn', 'error');
    } finally {
      setMarkingPaid(false);
    }
  };

  const keyword = search.trim().toLowerCase();
  const filtered = invoices.filter((inv) => {
    const matchFilter = filter === 'ALL' || inv.paymentStatus === filter;
    const matchSearch =
      keyword === '' ||
      inv.invoiceNumber.toLowerCase().includes(keyword) ||
      inv.bookingCode.toLowerCase().includes(keyword) ||
      inv.customerName.toLowerCase().includes(keyword) ||
      (inv.customerPhone ?? '').includes(keyword);
    return matchFilter && matchSearch;
  });

  const pendingCount = invoices.filter((inv) => inv.paymentStatus === 'PENDING').length;
  const paidCount = invoices.length - pendingCount;
  const filterOptions: { key: FilterKey; label: string; count: number }[] = [
    { key: 'ALL', label: 'Tất cả', count: invoices.length },
    { key: 'PENDING', label: 'Chưa thanh toán', count: pendingCount },
    { key: 'PAID', label: 'Đã thanh toán', count: paidCount },
  ];

  // Nội dung khung bảng: đang tải / trống / danh sách
  const renderTable = () => {
    if (loading) {
      return (
        <div className="flex justify-center py-16">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-sky-600" />
        </div>
      );
    }
    if (filtered.length === 0) {
      return <p className="text-center text-gray-500 py-16 text-sm">Chưa có hóa đơn nào</p>;
    }
    return (
      <table className="w-full text-sm">
        <thead className="bg-gray-50/80 text-gray-600 text-left text-xs uppercase tracking-wide">
          <tr>
            <th className="px-4 py-3 font-bold">Số hóa đơn</th>
            <th className="px-4 py-3 font-bold">Khách hàng</th>
            <th className="px-4 py-3 font-bold">Mã lịch khám</th>
            <th className="px-4 py-3 font-bold">Ngày lập</th>
            <th className="px-4 py-3 font-bold text-right">Tổng tiền</th>
            <th className="px-4 py-3 font-bold text-center">Trạng thái</th>
            <th className="px-4 py-3 font-bold text-center">Hành động</th>
          </tr>
        </thead>
        <tbody>
          {filtered.map((inv) => (
            <tr key={inv.id} className="border-t border-gray-100 hover:bg-gray-50/60">
              <td className="px-4 py-3 font-mono font-semibold text-gray-800">{inv.invoiceNumber}</td>
              <td className="px-4 py-3">
                <p className="font-medium text-gray-800">{inv.customerName}</p>
                {inv.customerPhone && <p className="text-xs text-gray-500">{inv.customerPhone}</p>}
              </td>
              <td className="px-4 py-3 font-mono text-xs text-gray-600">{inv.bookingCode}</td>
              <td className="px-4 py-3 text-gray-600 whitespace-nowrap">
                {new Date(inv.createdAt).toLocaleDateString('vi-VN')}
              </td>
              <td className="px-4 py-3 text-right font-bold text-rose-600 whitespace-nowrap">
                {formatMoney(inv.totalAmount)}
              </td>
              <td className="px-4 py-3 text-center">
                <PaymentStatusBadge invoice={inv} />
              </td>
              <td className="px-4 py-3">
                <div className="flex items-center justify-center gap-1.5">
                  <button
                    onClick={() => setViewing(inv)}
                    className="p-2 text-sky-600 hover:bg-sky-50 rounded-lg transition"
                    title="Xem chi tiết"
                  >
                    <Eye size={15} />
                  </button>
                  {inv.paymentStatus === 'PENDING' && (
                    <button
                      onClick={() => setCashTarget(inv)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded-lg transition"
                    >
                      <Banknote size={14} /> Đã thu tiền
                    </button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-sky-500 to-cyan-500 flex items-center justify-center text-white shadow-sm">
          <Receipt size={20} />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-gray-800">Hóa đơn khám</h1>
          <p className="text-sm text-gray-500 mt-0.5">Tự lập khi bác sĩ hoàn thành lịch khám (dịch vụ + thuốc đã phát)</p>
        </div>
      </div>

      {/* Bộ lọc */}
      <div className="bg-white rounded-2xl ring-1 ring-gray-100 shadow-sm p-4 flex flex-col md:flex-row md:items-center gap-3">
        <div className="relative flex-1 max-w-md">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Số hóa đơn, mã lịch, tên hoặc SĐT khách..."
            className="w-full border border-gray-200 rounded-xl pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500/20 focus:border-sky-500"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          {filterOptions.map((option) => (
            <button
              key={option.key}
              onClick={() => setFilter(option.key)}
              className={`px-3 py-1.5 rounded-full text-sm font-medium transition ${
                filter === option.key ? 'bg-sky-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {option.label} ({option.count})
            </button>
          ))}
        </div>
      </div>

      {/* Bảng */}
      <div className="bg-white rounded-2xl ring-1 ring-gray-100 shadow-sm overflow-x-auto">
        {renderTable()}
      </div>

      {/* Modal chi tiết */}
      {viewing && (
        <>
          <div className="fixed inset-0 bg-black/50 z-40" onClick={() => setViewing(null)} />
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
            <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto pointer-events-auto">
              <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
                <div>
                  <h2 className="text-lg font-bold text-gray-800">Chi tiết hóa đơn</h2>
                  <p className="text-sm text-gray-500">{viewing.customerName}</p>
                </div>
                <button onClick={() => setViewing(null)} className="p-1.5 hover:bg-gray-100 rounded-lg" aria-label="Đóng">
                  <X size={18} />
                </button>
              </div>
              <div className="p-5">
                <InvoiceDetail invoice={viewing} />
              </div>
              {viewing.paymentStatus === 'PENDING' && (
                <div className="px-5 pb-5">
                  <button
                    onClick={() => setCashTarget(viewing)}
                    className="w-full inline-flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2.5 rounded-xl text-sm font-semibold transition"
                  >
                    <Banknote size={16} /> Đã thu tiền mặt
                  </button>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      <ConfirmModal
        open={cashTarget !== null}
        title="Xác nhận đã thu tiền"
        variant="info"
        message={
          cashTarget && (
            <>
              Đã thu <span className="font-semibold">{formatMoney(cashTarget.totalAmount)}</span> tiền mặt cho hóa đơn{' '}
              <span className="font-mono font-semibold">{cashTarget.invoiceNumber}</span>?
            </>
          )
        }
        confirmLabel="Đã thu tiền"
        loading={markingPaid}
        onConfirm={handleMarkPaid}
        onCancel={() => setCashTarget(null)}
      />
    </div>
  );
}
