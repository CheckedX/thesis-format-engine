import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    port: 5000,
    host: '0.0.0.0',
    allowedHosts: true,
    // 禁用HMR overlay，避免WebSocket连接错误影响页面
    hmr: false,
    watch: {
      usePolling: true,
      interval: 100,
    }
  },
});
