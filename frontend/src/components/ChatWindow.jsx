import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Button, message } from 'antd';
import { SendOutlined, CustomerServiceOutlined, FileTextOutlined, ShoppingOutlined } from '@ant-design/icons';
import ChatMessage from './ChatMessage';
import { streamChat } from '../services/api';

const WELCOME_MESSAGES = [
  {
    role: 'assistant',
    content: '您好！我是智能客服助手，请问有什么可以帮助您的？',
    timestamp: new Date(),
  },
];

const QUICK_ACTIONS = [
  { icon: <FileTextOutlined />, text: '查询请假制度', prompt: '请帮我查询公司的请假制度' },
  { icon: <ShoppingOutlined />, text: '报事报修', prompt: '我要报修，报修单号是 REP-2024-001' },
  { icon: <CustomerServiceOutlined />, text: '其他咨询', prompt: '您好，我想咨询一下' },
];

const ChatWindow = () => {
  const [messages, setMessages] = useState(WELCOME_MESSAGES);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const messageListRef = useRef(null);
  const inputRef = useRef(null);

  // 自动滚动到底部
  useEffect(() => {
    if (messageListRef.current) {
      messageListRef.current.scrollTop = messageListRef.current.scrollHeight;
    }
  }, [messages, streamingContent]);

  // 处理流式消息
  const handleStreamMessage = useCallback((chunk, fullContent) => {
    setStreamingContent(fullContent);
  }, []);

  // 处理流式完成
  const handleStreamComplete = useCallback((fullContent) => {
    setMessages(prev => [
      ...prev.slice(0, -1),
      {
        role: 'assistant',
        content: fullContent,
        timestamp: new Date(),
      },
    ]);
    setStreamingContent('');
    setIsLoading(false);
  }, []);

  // 处理流式错误
  const handleStreamError = useCallback((error) => {
    message.error('消息发送失败，请重试');
    setIsLoading(false);
    setStreamingContent('');
    
    // 移除加载中的消息
    setMessages(prev => prev.filter((_, idx) => idx !== prev.length - 1 || prev.length <= 1));
  }, []);

  // 发送消息
  const handleSend = useCallback(async () => {
    const content = inputValue.trim();
    if (!content || isLoading) return;

    const userMessage = {
      role: 'user',
      content,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    // 添加一个占位消息用于流式更新
    setMessages(prev => [
      ...prev,
      {
        role: 'assistant',
        content: '',
        timestamp: new Date(),
        isStreaming: true,
      },
    ]);

    await streamChat(
      [...messages, userMessage],
      handleStreamMessage,
      handleStreamComplete,
      handleStreamError
    );
  }, [inputValue, isLoading, messages, handleStreamMessage, handleStreamComplete, handleStreamError]);

  // 快捷操作
  const handleQuickAction = useCallback((prompt) => {
    setInputValue(prompt);
    inputRef.current?.focus();
  }, []);

  // 键盘发送
  const handleKeyDown = useCallback((e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }, [handleSend]);

  return (
    <div className="chat-container">
      {/* 头部 */}
      <div className="chat-header">
        <CustomerServiceOutlined style={{ fontSize: 24 }} />
        <div>
          <h1>智能客服系统</h1>
          <span className="chat-status">
            {isLoading ? '处理中...' : '在线'}
          </span>
        </div>
      </div>

      {/* 消息列表 */}
      <div className="message-list" ref={messageListRef}>
        {messages.map((msg, idx) => (
          <ChatMessage
            key={idx}
            message={msg}
            isStreaming={msg.isStreaming && isLoading}
          />
        ))}
        
        {/* 流式输出中的消息 */}
        {streamingContent && (
          <ChatMessage
            message={{
              role: 'assistant',
              content: streamingContent,
              timestamp: new Date(),
            }}
            isStreaming={true}
          />
        )}

        {/* 欢迎页面（无消息时） */}
        {messages.length === 1 && !streamingContent && (
          <div className="welcome-container">
            <div className="welcome-icon">🤖</div>
            <h2 className="welcome-title">智能客服助手</h2>
            <p className="welcome-desc">
              我可以帮您查询报事报修进度、公司章程政策，以及解答各类问题。
            </p>
            <div className="quick-actions">
              {QUICK_ACTIONS.map((action, idx) => (
                <Button
                  key={idx}
                  icon={action.icon}
                  onClick={() => handleQuickAction(action.prompt)}
                  disabled={isLoading}
                >
                  {action.text}
                </Button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* 输入区域 */}
      <div className="input-area">
        <div className="input-wrapper">
          <textarea
            ref={inputRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="请输入您的问题，按 Enter 发送..."
            rows={1}
            disabled={isLoading}
          />
          <Button
            type="primary"
            icon={<SendOutlined />}
            onClick={handleSend}
            loading={isLoading}
            disabled={!inputValue.trim()}
          >
            发送
          </Button>
        </div>
      </div>
    </div>
  );
};

export default ChatWindow;
