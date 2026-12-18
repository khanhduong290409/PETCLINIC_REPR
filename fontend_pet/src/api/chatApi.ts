import { getAuthHeaders } from './apiClient';

const API = `${import.meta.env.VITE_API_URL || 'http://localhost:8080'}/api/chat`;

// Một tin nhắn trước đó trong cuộc trò chuyện — gửi kèm để chatbot hiểu ngữ cảnh ("còn giờ nào khác không?")
export interface ChatHistoryItem {
    role: 'user' | 'assistant';
    content: string;
}

export const chatApi = {
    async sendMessage(message: string, history: ChatHistoryItem[]): Promise<string> {
        const res = await fetch(API, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
            body: JSON.stringify({ message, history }),
        });
        if (!res.ok) throw new Error('Failed to send message');
        const data = await res.json();
        return data.reply;
    },
};
