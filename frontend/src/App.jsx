import React from 'react';
import { Layout, Menu, theme } from 'antd';
import {
  CustomerServiceOutlined,
  FileTextOutlined,
  HistoryOutlined,
  SettingOutlined,
} from '@ant-design/icons';
import ChatWindow from './components/ChatWindow';

const { Header, Sider, Content } = Layout;

const App = () => {
  const {
    token: { colorBgContainer, borderRadiusLG },
  } = theme.useToken();

  const [selectedMenu, setSelectedMenu] = React.useState('chat');

  const menuItems = [
    {
      key: 'chat',
      icon: <CustomerServiceOutlined />,
      label: '智能问答',
    },
    {
      key: 'policy',
      icon: <FileTextOutlined />,
      label: '章程查询',
    },
    {
      key: 'history',
      icon: <HistoryOutlined />,
      label: '历史记录',
    },
    {
      key: 'settings',
      icon: <SettingOutlined />,
      label: '系统设置',
    },
  ];

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header
        style={{
          display: 'flex',
          alignItems: 'center',
          background: '#001529',
          padding: '0 24px',
        }}
      >
        <div
          style={{
            color: 'white',
            fontSize: 20,
            fontWeight: 'bold',
            marginRight: 48,
          }}
        >
          智能客服系统
        </div>
      </Header>
      <Layout>
        <Sider
          width={200}
          style={{
            background: colorBgContainer,
          }}
        >
          <Menu
            mode="inline"
            selectedKeys={[selectedMenu]}
            onClick={({ key }) => setSelectedMenu(key)}
            style={{ height: '100%', borderRight: 0 }}
            items={menuItems}
          />
        </Sider>
        <Layout style={{ padding: '0' }}>
          <Content
            style={{
              margin: 0,
              minHeight: 280,
              background: colorBgContainer,
              borderRadius: borderRadiusLG,
            }}
          >
            {selectedMenu === 'chat' && <ChatWindow />}
            {selectedMenu === 'policy' && (
              <div style={{ padding: 24, textAlign: 'center', color: '#999' }}>
                章程查询功能开发中...
              </div>
            )}
            {selectedMenu === 'history' && (
              <div style={{ padding: 24, textAlign: 'center', color: '#999' }}>
                历史记录功能开发中...
              </div>
            )}
            {selectedMenu === 'settings' && (
              <div style={{ padding: 24, textAlign: 'center', color: '#999' }}>
                系统设置功能开发中...
              </div>
            )}
          </Content>
        </Layout>
      </Layout>
    </Layout>
  );
};

export default App;