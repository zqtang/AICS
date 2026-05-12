import React, { memo } from 'react';
import { UserOutlined, RobotOutlined } from '@ant-design/icons';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneLight } from 'react-syntax-highlighter/dist/esm/styles/prism';
import dayjs from 'dayjs';

const ChatMessage = memo(({ message, isStreaming = false }) => {
  const { role, content, timestamp, toolCalls } = message;
  const isUser = role === 'user';
  
  const formatTime = (ts) => {
    if (!ts) return '';
    const time = ts instanceof Date ? ts : new Date(ts);
    return dayjs(time).format('HH:mm');
  };

  return (
    <div className={`message-item ${isUser ? 'user' : 'assistant'}`}>
      <div className="message-avatar">
        {isUser ? <UserOutlined /> : <RobotOutlined />}
      </div>
      <div className="message-content">
        <div className="message-bubble">
          {!isUser && toolCalls && toolCalls.length > 0 && (
            <div className="tool-calls">
              {toolCalls.map((tool, idx) => (
                <div key={idx} className="tool-call">
                  <div className="tool-call-title">
                    🔧 正在调用: {tool.name}
                  </div>
                  <div className="tool-call-content">
                    参数: {JSON.stringify(tool.arguments)}
                  </div>
                </div>
              ))}
            </div>
          )}
          {!isUser ? (
            <ReactMarkdown
              components={{
                code({ node, inline, className, children, ...props }) {
                  const match = /language-(\w+)/.exec(className || '');
                  return !inline && match ? (
                    <SyntaxHighlighter
                      style={oneLight}
                      language={match[1]}
                      PreTag="pre"
                      {...props}
                    >
                      {String(children).replace(/\n$/, '')}
                    </SyntaxHighlighter>
                  ) : (
                    <code className={className} {...props}>
                      {children}
                    </code>
                  );
                },
              }}
            >
              {content || ''}
            </ReactMarkdown>
          ) : (
            <span>{content}</span>
          )}
          {isStreaming && !content && (
            <div className="loading-indicator">
              <div className="loading-dots">
                <span></span>
                <span></span>
                <span></span>
              </div>
              <span>思考中...</span>
            </div>
          )}
        </div>
        <div className="message-time">
          {formatTime(timestamp)}
        </div>
      </div>
    </div>
  );
});

ChatMessage.displayName = 'ChatMessage';

export default ChatMessage;
