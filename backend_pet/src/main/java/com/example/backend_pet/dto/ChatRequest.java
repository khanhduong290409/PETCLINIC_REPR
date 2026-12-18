package com.example.backend_pet.dto;

import lombok.Data;

import java.util.List;

@Data
public class ChatRequest {
    private String message;
    // Các tin nhắn trước đó trong cuộc trò chuyện (cũ → mới) để chatbot hiểu ngữ cảnh. Có thể null.
    private List<HistoryItem> history;

    @Data
    public static class HistoryItem {
        private String role;    // "user" | "assistant" — vai khác bị bỏ qua
        private String content;
    }
}
