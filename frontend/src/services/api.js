import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

// 创建 axios 实例
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// SSE 流式调用聊天接口
export const streamChat = async (messages, onMessage, onComplete, onError) => {
  try {
    const response = await fetch(`${API_BASE_URL}/v1/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ messages }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let fullContent = '';

    while (true) {
      const { done, value } = await reader.read();
      
      if (done) {
        onComplete?.(fullContent);
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') {
            onComplete?.(fullContent);
            return;
          }
          try {
            const parsed = JSON.parse(data);
            if (parsed.content) {
              fullContent += parsed.content;
              onMessage?.(parsed.content, fullContent);
            }
          } catch (e) {
            // 忽略解析错误
          }
        }
      }
    }
  } catch (error) {
    onError?.(error);
  }
};

// 非流式调用
export const sendChat = async (messages) => {
  const response = await apiClient.post('/v1/chat', { messages });
  return response.data;
};

// 查询订单状态
export const queryRepairOrder = async (orderId) => {
  const response = await apiClient.get(`/v1/tools/repair-order/${orderId}`);
  return response.data;
};

// 查询章程
export const queryPolicy = async (keyword) => {
  const response = await apiClient.post('/v1/tools/policy', { keyword });
  return response.data;
};

export default apiClient;
