import { FileText, Stethoscope, Pill, ClipboardList, CalendarCheck, Clock, Paperclip } from 'lucide-react';
import type { MedicalResponse } from '../../api/medicalRecordApi';

const DEFAULT_PET_IMAGES: Record<string, string> = {
  DOG: '/assets/default-dog.svg',
  CAT: '/assets/default-cat.svg',
  BIRD: '/assets/default-bird.svg',
  RABBIT: '/assets/default-rabbit.svg',
  HAMSTER: '/assets/default-hamster.svg',
  OTHER: '/assets/default-pet.svg',
};
//tức là 2 chỗ xem medical ở appointment và mypets dẫn đến 2 nơi hiển thị khác nhau 
//MyAppointment -> AppointmentMedicalRecord
//MyPets -> PetMedicalRecord
//và cả 2 đều dùng chung MedicalRecordCard để hiển thị thẻ medical
export function MedicalRecordCard({
  record,
  showPetHeader = false,
  badgeLabel,
}: {
  record: MedicalResponse;
  showPetHeader?: boolean;
  badgeLabel?: string;
}) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
      {/* Pet header — dùng khi 1 trang có nhiều pet (AppointmentMedicalRecords) */}
      {showPetHeader && (
        <div className="flex items-center gap-4 px-6 py-4 bg-sky-50 border-b border-sky-100">
          {record.petImageUrl ? (
            <img
              src={record.petImageUrl}
              alt={record.petName}
              className="w-14 h-14 rounded-full object-cover border-2 border-white shadow-sm"
            />
          ) : (
            <img
            src={DEFAULT_PET_IMAGES[record.petSpecies]}
            className="w-14 h-14 rounded-full object-cover border-2 border-white shadow-sm"
            />
          )}
          <div>
            <h2 className="text-lg font-bold text-gray-800">{record.petName}</h2>
            <p className="text-sm text-sky-600">Kết quả khám lâm sàng</p>
          </div>
        </div>
      )}

      {/* Date + booking badge — dùng khi list nhiều lần khám của 1 pet (PetMedicalRecords) */}
      {!showPetHeader && (
        <div className="flex items-center justify-between px-6 py-3 bg-gray-50 border-b border-gray-100">
          <div className="flex items-center gap-2">
            <Clock size={14} className="text-gray-400" />
            <span className="text-sm font-semibold text-sky-700">
              {new Date(record.appointmentDate).toLocaleDateString('vi-VN', {
                year: 'numeric', month: 'long', day: 'numeric',
              })}
            </span>
            {badgeLabel && (
              <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded-full font-semibold">
                {badgeLabel}
              </span>
            )}
          </div>
          <span className="font-mono text-xs text-gray-400">{record.bookingCode}</span>
        </div>
      )}

      {/* Medical content */}
      <div className="p-6 space-y-5">
        <MedicalSection
          icon={<Stethoscope size={16} className="text-rose-500" />}
          label="Chẩn đoán"
          value={record.diagnosis}
          colorClass="border-rose-200 bg-rose-50 text-rose-900"
          emptyText="Chưa có chẩn đoán"
        />
        <MedicalSection
          icon={<ClipboardList size={16} className="text-sky-500" />}
          label="Phương pháp điều trị"
          value={record.treatment}
          colorClass="border-sky-200 bg-sky-50 text-sky-900"
          emptyText="Chưa có thông tin điều trị"
        />
        <PrescriptionSection record={record} />
        {record.notes && (
          <MedicalSection
            icon={<FileText size={16} className="text-amber-500" />}
            label="Ghi chú của bác sĩ"
            value={record.notes}
            colorClass="border-amber-200 bg-amber-50 text-amber-900"
            emptyText=""
          />
        )}

        {record.followUpDate && (
          <div className="flex items-center gap-3 bg-green-50 border border-green-200 rounded-lg px-4 py-3">
            <CalendarCheck size={18} className="text-green-600 shrink-0" />
            <div>
              <p className="text-xs text-green-600 font-medium">Lịch tái khám</p>
              <p className="text-sm font-bold text-green-700">
                {new Date(record.followUpDate).toLocaleDateString('vi-VN', {
                  weekday: 'long', year: 'numeric', month: 'long', day: 'numeric',
                })}
              </p>
            </div>
          </div>
        )}

        {/* Ảnh bệnh án — grid khi có nhiều ảnh, placeholder khi rỗng */}
        <div>
          <div className="flex items-center gap-2 mb-2">
            <Paperclip size={15} className="text-gray-400" />
            <p className="text-sm font-semibold text-gray-500">
              Ảnh bệnh án (X-quang, xét nghiệm,...)
              {record.imageUrls && record.imageUrls.length > 0 && (
                <span className="ml-1 text-gray-400 font-normal">({record.imageUrls.length})</span>
              )}
            </p>
          </div>
          {record.imageUrls && record.imageUrls.length > 0 ? (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {record.imageUrls.map((url, idx) => (
                <a
                  key={idx}
                  href={url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block aspect-square border border-gray-200 rounded-lg overflow-hidden bg-gray-50 hover:opacity-90 hover:shadow-md transition"
                  title="Bấm để mở ảnh full size"
                >
                  <img
                    src={url}
                    alt={`Ảnh bệnh án ${idx + 1}`}
                    className="w-full h-full object-cover"
                  />
                </a>
              ))}
            </div>
          ) : (
            <div className="border-2 border-dashed border-gray-200 rounded-lg px-4 py-5 text-center">
              <p className="text-gray-400 text-sm">Chưa có ảnh đính kèm</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// Đơn thuốc: danh sách dòng thuốc (nếu có) + ghi chú/đơn dạng text cũ
function PrescriptionSection({ record }: { record: MedicalResponse }) {
  const items = record.prescriptionItems ?? [];
  if (items.length === 0) {
    return (
      <MedicalSection
        icon={<Pill size={16} className="text-violet-500" />}
        label="Đơn thuốc"
        value={record.prescription}
        colorClass="border-violet-200 bg-violet-50 text-violet-900"
        emptyText="Không có đơn thuốc"
      />
    );
  }
  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <Pill size={16} className="text-violet-500" />
        <p className="text-sm font-semibold text-gray-700">Đơn thuốc</p>
      </div>
      <ul className="space-y-2">
        {items.map((item, idx) => (
          <li key={idx} className="border border-violet-200 bg-violet-50 text-violet-900 rounded-lg px-4 py-3">
            <div className="flex items-start justify-between gap-3">
              <p className="text-sm font-semibold">{idx + 1}. {item.medicineName}</p>
              {item.quantity != null && (
                <span className="text-xs font-semibold bg-white ring-1 ring-violet-200 px-2 py-0.5 rounded-md shrink-0">
                  SL: {item.quantity}
                </span>
              )}
            </div>
            {item.usageNote && <p className="text-sm mt-1 whitespace-pre-wrap">{item.usageNote}</p>}
          </li>
        ))}
      </ul>
      {record.prescription && (
        <p className="text-sm text-violet-900 mt-2 px-1 whitespace-pre-wrap italic">{record.prescription}</p>
      )}
    </div>
  );
}

function MedicalSection({
  icon,
  label,
  value,
  colorClass,
  emptyText,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  colorClass: string;
  emptyText: string;
}) {
  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        {icon}
        <p className="text-sm font-semibold text-gray-700">{label}</p>
      </div>
      {value ? (
        <div className={`border rounded-lg px-4 py-3 ${colorClass}`}>
          <p className="text-sm whitespace-pre-wrap leading-relaxed">{value}</p>
        </div>
      ) : (
        emptyText && <p className="text-sm text-gray-400 italic px-1">{emptyText}</p>
      )}
    </div>
  );
}
