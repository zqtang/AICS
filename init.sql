-- AICS 数据库初始化脚本
-- 创建必要的表结构

-- 报事报修订单表
CREATE TABLE IF NOT EXISTS repair_orders (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(50) NOT NULL UNIQUE COMMENT '订单编号',
    title VARCHAR(200) NOT NULL COMMENT '报修标题',
    description TEXT COMMENT '报修描述',
    category VARCHAR(50) COMMENT '报修类别',
    status VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/processing/resolved/closed',
    priority VARCHAR(10) DEFAULT 'normal' COMMENT '优先级: low/normal/high/urgent',
    reporter_name VARCHAR(100) COMMENT '报修人姓名',
    reporter_phone VARCHAR(20) COMMENT '报修人电话',
    reporter_department VARCHAR(100) COMMENT '报修人部门',
    assigned_to VARCHAR(100) COMMENT '处理人',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    resolved_at TIMESTAMP NULL COMMENT '解决时间',
    INDEX idx_order_no (order_no),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报事报修订单表';

-- 章程条款表
CREATE TABLE IF NOT EXISTS policy_articles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE COMMENT '条款编号',
    title VARCHAR(200) NOT NULL COMMENT '条款标题',
    category VARCHAR(50) COMMENT '所属类别',
    content TEXT NOT NULL COMMENT '条款内容',
    version VARCHAR(20) COMMENT '版本号',
    effective_date DATE COMMENT '生效日期',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_code (code),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='章程条款表';

-- 对话历史表
CREATE TABLE IF NOT EXISTS chat_sessions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(100) NOT NULL UNIQUE COMMENT '会话ID',
    user_id VARCHAR(100) COMMENT '用户ID',
    title VARCHAR(200) COMMENT '会话标题',
    agent_mode VARCHAR(50) COMMENT 'Agent模式: react/plan_execute',
    model_provider VARCHAR(50) COMMENT '模型提供商',
    message_count INT DEFAULT 0 COMMENT '消息数量',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_session_id (session_id),
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='对话会话表';

-- 聊天消息表
CREATE TABLE IF NOT EXISTS chat_messages (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(100) NOT NULL COMMENT '会话ID',
    role VARCHAR(20) NOT NULL COMMENT '角色: user/assistant/system',
    content TEXT NOT NULL COMMENT '消息内容',
    token_count INT COMMENT 'Token数量',
    model_provider VARCHAR(50) COMMENT '模型提供商',
    tool_calls JSON COMMENT '工具调用记录',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_session_id (session_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='聊天消息表';

-- 插入示例报事报修数据
INSERT INTO repair_orders (order_no, title, description, category, status, priority, reporter_name, reporter_phone, reporter_department) VALUES
('REP-2024-001', '电梯故障报修', '3号楼电梯按钮失灵', '设施维修', 'resolved', 'high', '张三', '13800138001', '行政部'),
('REP-2024-002', '空调不制冷', '会议室空调无法制冷', '设施维修', 'processing', 'normal', '李四', '13800138002', '财务部'),
('REP-2024-003', '网络故障', '办公室网络频繁掉线', '网络维护', 'pending', 'urgent', '王五', '13800138003', '技术部')
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- 插入示例章程数据
INSERT INTO policy_articles (code, title, category, content, version, effective_date) VALUES
('POL-001', '请假管理制度', '人力资源', '## 请假类型\n\n### 年假\n- 工作满1年享受5天年假\n- 工作满3年享受10天年假\n- 工作满5年享受15天年假\n\n### 病假\n- 需提供医院证明\n- 3天内由部门经理批准\n- 超过3天需HR批准\n\n### 事假\n- 需提前申请\n- 全年累计不超过10天\n- 扣除当日工资', 'v2.0', '2024-01-01'),
('POL-002', '报销管理制度', '财务管理', '## 报销流程\n\n### 一般报销\n1. 填写报销单\n2. 部门经理审批\n3. 财务复核\n4. 出纳付款\n\n### 差旅报销\n- 需提供发票\n- 餐费补贴：国内100元/天\n- 交通费实报实销', 'v1.5', '2024-03-01')
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;
