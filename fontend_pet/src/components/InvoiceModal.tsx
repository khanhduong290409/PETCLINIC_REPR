import { useEffect, useState } from 'react';
import { QrCode, Receipt, X } from 'lucide-react';
import { invoiceApi, type InvoiceResponse } from '../api/invoiceApi';
import type { PaymentLinkResponse } from '../api/paymentApi';
import InvoiceDetail from './InvoiceDetail';
import PaymentQRModal from './PaymentQRModal';
import { useToast } from '../contexts/ToastContext';

// Khách xem hóa đơn của một lượt khám đã hoàn thành và thanh toán bằng QR (hoặc trả tiền mặt tại quầy)
export default function InvoiceModal({ bookingCode, onClose }: { bookingCode: string; onClose: () => void }) {
  const { showToast } = useToast();
  const [invoice, setInvoice] = useState<InvoiceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [payment, setPayment] = useState<PaymentLinkResponse | null>(null);
  const [creatingPayment, setCreatingPayment] = useState(false);

  const loadInvoice = async () => {
    try {
      setLoading(true);
      setError(null);
      setInvoice(await invoiceApi.getByBookingCode(bookingCode));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được hóa đơn');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInvoice();
  }, [bookingCode]);

  const handlePayQr = async () => {
    if (!invoice) return;
    try {
      setCreatingPayment(true);
      setPayment(await invoiceApi.createPayment(invoice.id));
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không tạo được mã QR', 'error');
    } finally {
      setCreatingPayment(false);
    }
  };

  // Đang hiện QR: modal QR thay cho modal hóa đơn
  if (payment && invoice) {
    return (
      <PaymentQRModal
        orderId={invoice.id}
        orderCode={payment.orderCode}
        qrCode={payment.qrCode}
        orderNumber={payment.orderNumber}
        transferContent={payment.transferContent}
        accountNumber={payment.accountNumber}
        bankName={payment.bankName}
        amount={payment.amount}
        infoTitle="Thông tin hóa đơn khám"
        codeLabel="Số hóa đơn"
        checkStatus={() => invoiceApi.checkPaymentStatus(invoice.id)}
        onPaid={() => {
          setPayment(null);
          showToast('Thanh toán hóa đơn thành công');
          loadInvoice();
        }}
        onClose={() => setPayment(null)}
      />
    );
  }

  return (
    <>
      <div className="fixed inset-0 bg-black/50 z-40" onClick={onClose} />
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto pointer-events-auto">
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
            <h2 className="text-lg font-bold text-gray-800 flex items-center gap-2">
              <Receipt size={18} className="text-sky-600" /> Hóa đơn khám
            </h2>
            <button onClick={onClose} className="p-1.5 hover:bg-gray-100 rounded-lg" aria-label="Đóng">
              <X size={18} />
            </button>
          </div>

          <div className="p-5">
            {loading && (
              <div className="flex justify-center py-10">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-sky-600" />
              </div>
            )}
            {!loading && error && <p className="text-sm text-rose-600 text-center py-6">{error}</p>}
            {!loading && invoice && <InvoiceDetail invoice={invoice} />}
          </div>

          {!loading && invoice && invoice.paymentStatus === 'PENDING' && (
            <div className="px-5 pb-5 space-y-2">
              <button
                onClick={handlePayQr}
                disabled={creatingPayment}
                className="w-full inline-flex items-center justify-center gap-2 bg-sky-600 hover:bg-sky-700 text-white px-4 py-2.5 rounded-xl text-sm font-semibold transition disabled:opacity-50"
              >
                <QrCode size={16} />
                {creatingPayment ? 'Đang tạo mã QR...' : 'Thanh toán chuyển khoản QR'}
              </button>
              <p className="text-xs text-gray-500 text-center">Hoặc thanh toán tiền mặt tại quầy phòng khám.</p>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
