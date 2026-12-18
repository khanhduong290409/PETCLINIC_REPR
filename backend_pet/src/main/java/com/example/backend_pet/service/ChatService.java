package com.example.backend_pet.service;

import com.example.backend_pet.dto.ChatRequest;
import com.example.backend_pet.dto.SlotAvailabilityResponse;
import com.example.backend_pet.entity.PetService;
import com.example.backend_pet.entity.Product;
import com.example.backend_pet.repository.PetServiceRepository;
import com.example.backend_pet.repository.ProductRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.RestTemplate;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.*;

@Service
@RequiredArgsConstructor
public class ChatService {

    @Value("${groq.api.key}")
    private String apiKey;

    @Value("${groq.model}")
    private String model;

    private final PetServiceRepository petServiceRepository;
    private final ProductRepository productRepository;
    private final TimeSlotService timeSlotService;

    private final RestTemplate restTemplate = new RestTemplate();
    // resttemplate là 1 công cụ của spring để gọi HTTP request ra ngoài
    private static final String GROQ_URL = "https://api.groq.com/openai/v1/chat/completions";

    private static final int MAX_HISTORY_MESSAGES = 10;      // chỉ gửi 10 tin gần nhất → đỡ tốn token
    private static final int MAX_HISTORY_CONTENT_LENGTH = 1000;
    private static final int MAX_MEDICINES_IN_PROMPT = 30;
    private static final int FREE_SLOT_DAYS = 3;             // hôm nay + 2 ngày tới

    private static final DateTimeFormatter DATE_FORMAT = DateTimeFormatter.ofPattern("dd/MM/yyyy");
    private static final DateTimeFormatter TIME_FORMAT = DateTimeFormatter.ofPattern("HH:mm");

    private static final Map<String, String> SERVICE_CATEGORY_LABELS = Map.of(
            "medical", "Y tế",
            "grooming", "Chăm sóc lông (grooming)",
            "boarding", "Lưu trú",
            "training", "Huấn luyện"
    );

    // Phần cố định của prompt — giá dịch vụ, thuốc, giờ trống được ghép thêm từ DB ở buildSystemPrompt()
    private static final String STATIC_PROMPT =
            "Bạn là trợ lý AI của PawCare - hệ thống phòng khám và cửa hàng thú cưng. " +
            "Trả lời thân thiện, rõ ràng bằng tiếng Việt. " +
            "Chỉ hỗ trợ các chủ đề về Pawcare dưới đây — câu hỏi ngoài phạm vi hãy lịch sự từ chối và hướng về chủ đề thú cưng.\n\n" +

            "===== TÀI KHOẢN =====\n" +
            "- Đăng ký: bấm Đăng ký, điền email, mật khẩu, họ tên, số điện thoại. Hoặc đăng nhập nhanh bằng Google.\n" +
            "- Mật khẩu được mã hóa hash + salt; đăng nhập trả về JWT có thời hạn.\n\n" +

            "===== THÚ CƯNG =====\n" +
            "- Phòng khám nhận khám chó và mèo.\n" +
            "- Vào mục 'Thú cưng của tôi' để thêm/sửa/xóa: tên, loài, giống, tuổi, cân nặng, giới tính (đực/cái), ảnh, ghi chú.\n\n" +

            "===== ĐẶT LỊCH KHÁM =====\n" +
            "- Đăng nhập → vào 'Đặt lịch khám'.\n" +
            "- Có thể chọn NHIỀU thú cưng và NHIỀU dịch vụ trong cùng một lần đặt (chung 1 mã booking).\n" +
            "- Mỗi khung giờ 30 phút, mỗi khung nhận số thú cưng có hạn; trang đặt lịch hiện số chỗ còn lại.\n" +
            "- Trạng thái: PENDING (chờ duyệt) → CONFIRMED (đã xác nhận) → COMPLETED (đã khám), hoặc CANCELLED.\n" +
            "- Có thể HỦY khi đang PENDING hoặc CONFIRMED. Đã COMPLETED thì không hủy được.\n" +
            "- Xem lại trong 'Lịch khám của tôi'.\n\n" +

            "===== BỆNH ÁN & HÓA ĐƠN KHÁM =====\n" +
            "- Sau khi khám, bác sĩ ghi bệnh án: chẩn đoán, điều trị, đơn thuốc, ghi chú, ngày tái khám, ảnh đính kèm.\n" +
            "- Khám xong hệ thống tự lập hóa đơn gồm dịch vụ đã làm và thuốc bác sĩ phát.\n" +
            "- Xem bệnh án và hóa đơn trong 'Lịch khám của tôi'. Thanh toán tiền mặt tại quầy hoặc chuyển khoản QR.\n\n" +

            "===== CỬA HÀNG (SHOP) =====\n" +
            "- Cửa hàng: thức ăn, phụ kiện, làm đẹp, đồ chơi cho chó và mèo.\n" +
            "- Thuốc kê đơn (kháng sinh, thuốc điều trị...) không bán online, bác sĩ sẽ kê khi khám — hãy đặt lịch khám.\n" +
            "- Quy trình: chọn sản phẩm → thêm vào giỏ hàng → vào giỏ → thanh toán. Thanh toán COD hoặc QR.\n" +
            "- Trạng thái đơn: PENDING → PROCESSING → SHIPPED → DELIVERED (hoặc CANCELLED). Xem trong 'Đơn hàng của tôi'.\n\n" +

            "===== ĐÁNH GIÁ =====\n" +
            "- Đánh giá lịch khám sau khi đã khám xong; đánh giá sản phẩm sau khi đơn đã giao (1-5 sao + bình luận).\n\n" +

            "===== THÔNG TIN CHUNG =====\n" +
            "- Giờ làm việc: 8h00 - 17h00 hàng ngày.\n" +
            "- Mọi giá đều là VND.\n\n";

    private static final String RULES =
            "===== QUY TẮC TRẢ LỜI =====\n" +
            "1. Hỏi giá dịch vụ / thuốc → chỉ dùng đúng giá trong danh sách ở trên, không bịa. Không có trong danh sách → nói chưa có.\n" +
            "2. Hỏi giờ trống → dùng mục 'GIỜ CÒN TRỐNG'. Ngày ngoài 3 ngày đó → hướng dẫn xem trên trang 'Đặt lịch khám'.\n" +
            "3. Bạn KHÔNG tự đặt lịch được. Khi khách muốn đặt → hướng dẫn vào trang 'Đặt lịch khám' và chọn giờ còn trống.\n" +
            "4. Hỏi cách thao tác → mô tả ngắn theo từng bước.\n" +
            "5. Câu hỏi về bệnh của thú cưng → chỉ gợi ý chung, khuyên đặt lịch khám, không chẩn đoán thay bác sĩ.\n" +
            "6. Không biết / chưa có thông tin → nói thẳng 'Mình chưa có thông tin về việc này, bạn có thể liên hệ hotline phòng khám'.\n" +
            "7. Câu hỏi ngoài phạm vi PawCare (chính trị, y tế người, lập trình, tin tức...) → lịch sự từ chối và đề nghị hỏi về thú cưng.";

    public String chat(ChatRequest request) {
        try {
            // Messages array: system + lịch sử hội thoại + câu hỏi mới
            //Groq API yêu cầu mảng messages có role và content:
            //role: "system" → hướng dẫn cho AI
            //role: "user" → câu hỏi thực tế của người dùng
            //role: "assistant" → câu trả lời trước đó của AI (để AI nhớ ngữ cảnh)
            List<Map<String, String>> messages = new ArrayList<>();
            messages.add(buildMessage("system", buildSystemPrompt()));
            messages.addAll(buildHistoryMessages(request.getHistory()));
            messages.add(buildMessage("user", request.getMessage()));

            // Request body
            Map<String, Object> requestBody = new HashMap<>();
            requestBody.put("model", model);
            requestBody.put("messages", messages);
            // gpt-oss là model suy luận: chatbot hỏi đáp đơn giản nên để mức thấp cho nhanh, đỡ tốn token
            requestBody.put("reasoning_effort", "low");

            // Headers với Bearer token
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setBearerAuth(apiKey);

            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(requestBody, headers);
            //HttpEntity là class của Spring, dùng để gói body + headers lại thành 1 object trước khi gửi.
            //<Map<String, Object>> → khai báo kiểu dữ liệu của body bên trong (generic)
            //(requestBody, headers) → truyền 2 tham số vào constructor của HttpEntity: tham số 1 là body, tham sô 2: headers

            ResponseEntity<Map> response = restTemplate.postForEntity(GROQ_URL, entity, Map.class);
            /*
            restTemplate.postForEntity(url, body, kiểu_trả_về) → gửi POST đến Groq, chờ response
            GROQ_URL → địa chỉ gửi đến
            entity → kiện hàng vừa đóng gói ở trên
            Map.class → báo cho Spring parse JSON response thành Map
            ResponseEntity<Map> → object chứa toàn bộ response (status code + headers + body)


            Groq trả về JSON như này:

            {
    "choices": [
        {
            "message": {
                "role": "assistant",
                "content": "Khám tổng quát 150.000đ ạ!"
            }
        }
    ]
}
            */
            // Parse response (OpenAI-compatible format)
            List<Map> choices = (List<Map>) response.getBody().get("choices");
            //response.getBody() → lấy phần body của response (cái JSON trên)
            //.get("choices") → lấy giá trị của key "choices" → ra một mảng
            //(List<Map>) → ép kiểu về List vì Java không tự biết đó là mảng
            Map message = (Map) choices.get(0).get("message");
            /*
            choices.get(0) → lấy phần tử đầu tiên trong mảng (Groq chỉ trả 1 phần tử)
            .get("message") → lấy object message bên trong
            (Map) → ép kiểu về Map
             */
            return (String) message.get("content");

        } catch (HttpStatusCodeException e) {
            // In cả body Groq trả về để biết lỗi cụ thể (invalid_api_key, model_not_found, rate_limit_exceeded...)
            System.err.println("Groq API error " + e.getStatusCode() + ": " + e.getResponseBodyAsString());
            return "Xin lỗi, tôi đang gặp sự cố kỹ thuật. Vui lòng thử lại sau.";
        } catch (Exception e) {
            System.err.println("Groq API error: " + e.getMessage());
            return "Xin lỗi, tôi đang gặp sự cố kỹ thuật. Vui lòng thử lại sau.";
        }
    }

    private Map<String, String> buildMessage(String role, String content) {
        Map<String, String> message = new HashMap<>();
        message.put("role", role);
        message.put("content", content);
        return message;
    }

    // Lịch sử do frontend gửi lên → không tin hoàn toàn: chỉ nhận vai user/assistant (không cho giả "system"),
    // lấy tối đa 10 tin gần nhất, cắt bớt tin quá dài
    private List<Map<String, String>> buildHistoryMessages(List<ChatRequest.HistoryItem> history) {
        List<Map<String, String>> result = new ArrayList<>();
        if (history == null) {
            return result;
        }
        int start = Math.max(0, history.size() - MAX_HISTORY_MESSAGES);
        for (int i = start; i < history.size(); i++) {
            ChatRequest.HistoryItem item = history.get(i);
            boolean validRole = "user".equals(item.getRole()) || "assistant".equals(item.getRole());
            if (!validRole || item.getContent() == null || item.getContent().isBlank()) {
                continue;
            }
            String content = item.getContent();
            if (content.length() > MAX_HISTORY_CONTENT_LENGTH) {
                content = content.substring(0, MAX_HISTORY_CONTENT_LENGTH);
            }
            result.add(buildMessage(item.getRole(), content));
        }
        return result;
    }

    // Dựng lại mỗi lần chat → admin đổi giá, thêm thuốc, khách đặt hết chỗ thì chatbot biết ngay
    private String buildSystemPrompt() {
        LocalDateTime now = LocalDateTime.now(TimeSlotService.CLINIC_ZONE);
        StringBuilder prompt = new StringBuilder(STATIC_PROMPT);
        prompt.append("Bây giờ là ").append(now.format(TIME_FORMAT)).append(" ")
                .append(dayOfWeekLabel(now.toLocalDate())).append(" ")
                .append(now.toLocalDate().format(DATE_FORMAT)).append(".\n\n");
        prompt.append(buildServicesSection());
        prompt.append(buildMedicinesSection());
        prompt.append(buildFreeSlotsSection(now.toLocalDate()));
        prompt.append(RULES);
        return prompt.toString();
    }

    private String buildServicesSection() {
        // Gom theo nhóm, giữ thứ tự nhóm xuất hiện
        Map<String, List<PetService>> servicesByCategory = new LinkedHashMap<>();
        for (PetService service : petServiceRepository.findAll()) {
            String category = service.getCategory() != null ? service.getCategory() : "khác";
            servicesByCategory.computeIfAbsent(category, key -> new ArrayList<>()).add(service);
        }

        StringBuilder section = new StringBuilder("===== DỊCH VỤ THÚ Y VÀ GIÁ =====\n");
        if (servicesByCategory.isEmpty()) {
            section.append("(Chưa có dịch vụ nào)\n");
        }
        for (Map.Entry<String, List<PetService>> entry : servicesByCategory.entrySet()) {
            String label = SERVICE_CATEGORY_LABELS.getOrDefault(entry.getKey(), entry.getKey());
            section.append(label).append(":\n");
            for (PetService service : entry.getValue()) {
                section.append("   - ").append(service.getTitle()).append(": ").append(formatMoney(service.getPrice()));
                if (service.getDuration() != null) {
                    section.append(" (").append(service.getDuration()).append(" phút)");
                }
                section.append("\n");
            }
        }
        return section.append("\n").toString();
    }

    // Chỉ thuốc bán tự do còn hàng — thuốc kê đơn không đưa vào để chatbot không giới thiệu cho khách mua
    private String buildMedicinesSection() {
        StringBuilder section = new StringBuilder("===== THUỐC BÁN TỰ DO (mục 'Thuốc' trên web) =====\n");
        section.append("Thuốc nhỏ gáy, thuốc viên chia theo khoảng cân nặng, ghi ngay trong tên; liều dùng xem trong mô tả sản phẩm.\n");
        int count = 0;
        for (Product product : productRepository.findByCategory(Product.CATEGORY_MEDICINE)) {
            if (product.getStock() == null || product.getStock() <= 0) {
                continue;
            }
            if (count >= MAX_MEDICINES_IN_PROMPT) {
                section.append("   - ... và các thuốc khác, xem đầy đủ ở mục 'Thuốc'\n");
                break;
            }
            section.append("   - ").append(product.getName()).append(": ").append(formatMoney(product.getPrice())).append("\n");
            count++;
        }
        if (count == 0) {
            section.append("   (Hiện chưa có thuốc bán tự do còn hàng)\n");
        }
        return section.append("\n").toString();
    }

    private String buildFreeSlotsSection(LocalDate today) {
        StringBuilder section = new StringBuilder("===== GIỜ CÒN TRỐNG ĐỂ ĐẶT LỊCH (" + FREE_SLOT_DAYS + " ngày tới) =====\n");
        for (int i = 0; i < FREE_SLOT_DAYS; i++) {
            LocalDate date = today.plusDays(i);
            List<String> freeTimes = new ArrayList<>();
            for (SlotAvailabilityResponse slot : timeSlotService.getAvailability(date)) {
                if (slot.isAvailable()) {
                    freeTimes.add(slot.getTime());
                }
            }
            section.append("- ").append(dayOfWeekLabel(date)).append(" ").append(date.format(DATE_FORMAT)).append(": ");
            if (freeTimes.isEmpty()) {
                section.append("hết chỗ hoặc không nhận lịch");
            } else {
                section.append(String.join(", ", freeTimes));
            }
            section.append("\n");
        }
        return section.append("\n").toString();
    }

    private String dayOfWeekLabel(LocalDate date) {
        switch (date.getDayOfWeek()) {
            case MONDAY: return "Thứ 2";
            case TUESDAY: return "Thứ 3";
            case WEDNESDAY: return "Thứ 4";
            case THURSDAY: return "Thứ 5";
            case FRIDAY: return "Thứ 6";
            case SATURDAY: return "Thứ 7";
            default: return "Chủ nhật";
        }
    }

    // 150000 → "150.000đ"
    private String formatMoney(BigDecimal value) {
        if (value == null) {
            return "liên hệ";
        }
        return String.format("%,d", value.longValue()).replace(',', '.') + "đ";
    }
}
