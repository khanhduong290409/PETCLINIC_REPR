package com.example.backend_pet.service;

import com.example.backend_pet.dto.MedicalRequest;
import com.example.backend_pet.dto.MedicalResponse;
import com.example.backend_pet.dto.PrescriptionItemDto;
import com.example.backend_pet.entity.Appointment;
import com.example.backend_pet.entity.MedicalRecord;
import com.example.backend_pet.entity.Pet;
import com.example.backend_pet.entity.PetService;
import com.example.backend_pet.entity.PrescriptionItem;
import com.example.backend_pet.entity.Product;
import com.example.backend_pet.repository.AppointmentRepository;
import com.example.backend_pet.repository.MedicalRecordRepository;
import com.example.backend_pet.repository.PetRepository;
import com.example.backend_pet.repository.PetServiceRepository;
import com.example.backend_pet.repository.ProductRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;


@Service
@RequiredArgsConstructor
public class MedicalService {
    private static final int MAX_IMAGES_PER_RECORD = 10;
    private static final int MAX_PRESCRIPTION_ITEMS = 30;

    private final AppointmentRepository appointmentRepository;
    private final MedicalRecordRepository medicalRecordRepository;
    private final PetRepository petRepository;
    private final PetServiceRepository petServiceRepository;
    private final ProductRepository productRepository;
    private final InvoiceService invoiceService;

    // viewerId, canViewAll lấy từ JWT ở controller: khách chỉ xem bệnh án của lịch mình đặt; bác sĩ, admin xem tất cả
    public List<MedicalResponse> getRecord(String bookingCode, Long viewerId, boolean canViewAll) {
        List<Appointment> appointments = appointmentRepository.findByBookingCode(bookingCode);
        List<MedicalResponse> result = new ArrayList<>();
        for (Appointment apt : appointments) {
            if (!canViewAll && !apt.getUser().getId().equals(viewerId)) {
                throw new RuntimeException("Bạn không có quyền xem bệnh án này");
            }
            MedicalRecord record = medicalRecordRepository.findByAppointmentId(apt.getId()).orElse(null);
            if (record != null) {
                result.add(mapToMedicalResponse(apt, record));
            }
        }
        return result;
    }

    // Bác sĩ cần xem lịch sử khám của pet đang điều trị nên được xem mọi pet; khách chỉ xem pet của mình
    public List<MedicalResponse> getRecordsByPet(Long petId, Long viewerId, boolean canViewAll) {
        if (!canViewAll) {
            Pet pet = petRepository.findById(petId)
                    .orElseThrow(() -> new RuntimeException("Pet not found"));
            if (!pet.getOwner().getId().equals(viewerId)) {
                throw new RuntimeException("Bạn không có quyền xem bệnh án này");
            }
        }
        List<MedicalRecord> records = medicalRecordRepository
                .findByAppointment_PetIdOrderByAppointment_AppointmentDateDesc(petId);
        List<MedicalResponse> result = new ArrayList<>();
        for (MedicalRecord record : records) {
            result.add(mapToMedicalResponse(record.getAppointment(), record));
        }
        return result;
    }

    private MedicalResponse mapToMedicalResponse(Appointment apt, MedicalRecord record) {
        return MedicalResponse.builder()
                .id(record.getId())
                .appointmentId(apt.getId())
                .bookingCode(apt.getBookingCode())
                .appointmentDate(apt.getAppointmentDate())
                .petName(apt.getPet().getName())
                .petImageUrl(apt.getPet().getImageUrl())
                .petSpecies(apt.getPet().getSpecies().name())
                .diagnosis(record.getDiagnosis())
                .treatment(record.getTreatment())
                .prescription(record.getPrescription())
                .notes(record.getNotes())
                .followUpDate(record.getFollowUpDate())
                .imageUrls(record.getImageUrls() != null ? new ArrayList<>(record.getImageUrls()) : new ArrayList<>())
                .prescriptionItems(toItemDtos(record.getPrescriptionItems()))
                .serviceIds(toServiceIds(apt.getServices()))
                .appointmentStatus(apt.getStatus().name())
                .build();
    }

    private List<Long> toServiceIds(List<PetService> services) {
        List<Long> ids = new ArrayList<>();
        for (PetService service : services) {
            ids.add(service.getId());
        }
        return ids;
    }

    private List<PrescriptionItemDto> toItemDtos(List<PrescriptionItem> items) {
        List<PrescriptionItemDto> result = new ArrayList<>();
        if (items == null) return result;
        for (PrescriptionItem item : items) {
            result.add(PrescriptionItemDto.builder()
                    .productId(item.getProductId())
                    .medicineName(item.getMedicineName())
                    .quantity(item.getQuantity())
                    .usageNote(item.getUsageNote())
                    .build());
        }
        return result;
    }

    // doctorId lấy từ JWT ở controller — chỉ bác sĩ được phân công lịch này mới được ghi bệnh án
    @Transactional
    public MedicalResponse saveRecord(Long appointmentId, Long doctorId, MedicalRequest medicalRequest) {
        Appointment appointment = appointmentRepository.findById(appointmentId)
                .orElseThrow(() -> new RuntimeException("Appointment not found"));
        if (appointment.getDoctor() == null || !appointment.getDoctor().getId().equals(doctorId)) {
            throw new RuntimeException("Bạn không được phân công lịch khám này");
        }

        MedicalRecord record = medicalRecordRepository.findByAppointmentId(appointmentId)
                .orElseThrow(() -> new RuntimeException("Medical record not found"));

        record.setDiagnosis(medicalRequest.getDiagnosis());
        record.setNotes((medicalRequest.getNotes()));
        record.setPrescription(medicalRequest.getPrescription());
        record.setTreatment(medicalRequest.getTreatment());
        record.setFollowUpDate(medicalRequest.getFollowUpDate());

        // Validate + replace toàn bộ list ảnh — @ElementCollection sẽ tự xóa row cũ và insert mới
        List<String> incoming = medicalRequest.getImageUrls() != null ? medicalRequest.getImageUrls() : new ArrayList<>();
        if (incoming.size() > MAX_IMAGES_PER_RECORD) {
            throw new IllegalArgumentException("Mỗi bệnh án tối đa " + MAX_IMAGES_PER_RECORD + " ảnh");
        }
        record.getImageUrls().clear();
        record.getImageUrls().addAll(incoming);

        // Đã hoàn thành = đã lập hóa đơn + đã trừ kho → không đổi dịch vụ / đơn thuốc nữa,
        // chỉ còn sửa được chẩn đoán, điều trị, ghi chú, ảnh (ở trên)
        boolean completed = appointment.getStatus() == Appointment.AppointmentStatus.COMPLETED;
        if (!completed) {
            if (medicalRequest.getServiceIds() != null) {
                updateServices(appointment, medicalRequest.getServiceIds());
            }
            List<PrescriptionItem> newItems = buildPrescriptionItems(medicalRequest.getPrescriptionItems());
            checkStockForBooking(appointment, newItems);
            record.getPrescriptionItems().clear();
            record.getPrescriptionItems().addAll(newItems);
        }

        MedicalRecord savedRecord = medicalRecordRepository.save(record);
        return mapToMedicalResponse(appointment, savedRecord);
    }

    // Dịch vụ thực tế đã làm — dùng lại quan hệ Appointment.services (bảng appointment_services)
    private void updateServices(Appointment appointment, List<Long> serviceIds) {
        if (serviceIds.isEmpty()) {
            throw new RuntimeException("Mỗi thú cưng phải có ít nhất 1 dịch vụ");
        }
        List<PetService> services = petServiceRepository.findAllById(serviceIds);
        if (services.size() != serviceIds.size()) {
            throw new RuntimeException("Có dịch vụ không còn tồn tại, vui lòng tải lại trang");
        }
        appointment.getServices().clear();
        appointment.getServices().addAll(services);
        appointmentRepository.save(appointment);
    }

    // Bỏ dòng trống tên; thuốc chọn từ danh mục phải đúng là thuốc và có số lượng (để tính tiền + trừ kho)
    private List<PrescriptionItem> buildPrescriptionItems(List<PrescriptionItemDto> incomingItems) {
        if (incomingItems == null) {
            incomingItems = new ArrayList<>();
        }
        if (incomingItems.size() > MAX_PRESCRIPTION_ITEMS) {
            throw new IllegalArgumentException("Mỗi đơn thuốc tối đa " + MAX_PRESCRIPTION_ITEMS + " loại thuốc");
        }
        List<PrescriptionItem> newItems = new ArrayList<>();
        for (PrescriptionItemDto dto : incomingItems) {
            String name = dto.getMedicineName() != null ? dto.getMedicineName().trim() : "";
            if (name.isEmpty()) continue;
            if (dto.getQuantity() != null && dto.getQuantity() < 1) {
                throw new IllegalArgumentException("Số lượng thuốc \"" + name + "\" phải lớn hơn 0");
            }
            if (dto.getProductId() != null) {
                Product product = productRepository.findById(dto.getProductId())
                        .orElseThrow(() -> new RuntimeException("Thuốc \"" + name + "\" không còn trong danh mục"));
                if (!product.belongsToMedicineCatalog()) {
                    throw new RuntimeException("\"" + product.getName() + "\" không phải thuốc trong danh mục");
                }
                if (dto.getQuantity() == null) {
                    throw new RuntimeException("Nhập số lượng cho thuốc \"" + name + "\"");
                }
            }
            newItems.add(PrescriptionItem.builder()
                    .productId(dto.getProductId())
                    .medicineName(name)
                    .quantity(dto.getQuantity())
                    .usageNote(dto.getUsageNote() != null ? dto.getUsageNote().trim() : null)
                    .build());
        }
        return newItems;
    }

    // Cộng dồn số lượng mỗi thuốc của mọi pet cùng lượt đặt (đơn đang lưu + đơn đã lưu của pet khác) rồi so với tồn kho
    private void checkStockForBooking(Appointment appointment, List<PrescriptionItem> newItems) {
        Map<Long, Integer> quantities = new HashMap<>();
        addQuantities(quantities, newItems);

        List<Appointment> group = appointmentRepository.findByBookingCode(appointment.getBookingCode());
        for (Appointment other : group) {
            if (other.getId().equals(appointment.getId())) {
                continue;
            }
            MedicalRecord otherRecord = medicalRecordRepository.findByAppointmentId(other.getId()).orElse(null);
            if (otherRecord != null) {
                addQuantities(quantities, otherRecord.getPrescriptionItems());
            }
        }
        invoiceService.checkMedicineStock(quantities);
    }

    private void addQuantities(Map<Long, Integer> quantities, List<PrescriptionItem> items) {
        for (PrescriptionItem item : items) {
            if (item.getProductId() != null && item.getQuantity() != null) {
                quantities.merge(item.getProductId(), item.getQuantity(), Integer::sum);
            }
        }
    }
}
