<template>
  <el-container class="app-container">
    <!-- 侧边栏 -->
    <el-aside width="220px" class="app-aside">
      <div class="logo">
        <h2>SimuEvaluation</h2>
        <span class="subtitle">AI图片评价系统</span>
      </div>
      <el-menu
        :default-active="$route.path"
        router
        background-color="#001529"
        text-color="#ffffffb3"
        active-text-color="#409EFF"
      >
        <el-menu-item index="/">
          <el-icon><DataAnalysis /></el-icon>
          <span>评价仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/evaluate">
          <el-icon><PictureFilled /></el-icon>
          <span>实时评价</span>
        </el-menu-item>
        <el-menu-item index="/batch">
          <el-icon><Files /></el-icon>
          <span>批量评价</span>
        </el-menu-item>
        <el-menu-item index="/results">
          <el-icon><List /></el-icon>
          <span>评价结果</span>
        </el-menu-item>
        <el-menu-item index="/config">
          <el-icon><Setting /></el-icon>
          <span>配置中心</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <!-- 主内容区 -->
    <el-container>
      <el-header class="app-header">
        <span class="page-title">{{ currentTitle }}</span>
      </el-header>
      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const titleMap = {
  '/': '评价仪表盘',
  '/evaluate': '实时评价',
  '/batch': '批量评价',
  '/results': '评价结果',
  '/config': '配置中心',
}

const currentTitle = computed(() => {
  return titleMap[route.path] || route.meta?.title || 'SimuEvaluation'
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body, #app {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.app-container {
  height: 100vh;
}

.app-aside {
  background: #001529;
  overflow-y: auto;
}

.logo {
  padding: 20px 16px;
  text-align: center;
  border-bottom: 1px solid #ffffff1a;
}

.logo h2 {
  color: #fff;
  font-size: 18px;
  margin-bottom: 4px;
}

.logo .subtitle {
  color: #ffffffa0;
  font-size: 12px;
}

.el-menu {
  border-right: none !important;
}

.app-header {
  background: #fff;
  border-bottom: 1px solid #e8e8e8;
  display: flex;
  align-items: center;
  padding: 0 24px;
  height: 56px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.app-main {
  background: #f5f7fa;
  padding: 20px;
  overflow-y: auto;
}
</style>
