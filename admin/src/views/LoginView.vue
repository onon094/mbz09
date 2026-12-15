<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { useAuthStore } from '@/stores'
import { errorMessage } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref()
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
})
const rules = {
  username: [{ required: true, message: '请输入手机号或用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

const features = [
  '线索跟进与会话抽检',
  '课件知识库与向量重建',
  '标准 RBAC 角色权限',
  '操作审计与运行监控',
]

async function handleLogin() {
  if (loading.value) return
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    await auth.login({
      username: form.username.trim(),
      password: form.password,
    })
    ElMessage.success('登录成功')
    const redirect =
      typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/')
        ? route.query.redirect
        : '/dashboard'
    await router.replace(redirect)
  } catch (error) {
    ElMessage.error(errorMessage(error, '登录失败'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-shell">
    <section class="brand-panel">
      <div class="brand-top">
        <span class="brand-mark">码</span>
        <span class="brand-name">码帮智 AI 平台</span>
      </div>
      <div class="brand-main">
        <p class="eyebrow">管理后台 · 运营与教研一体化</p>
        <h1>让每一个教学动作<br />都有数据可循</h1>
        <ul class="feature-list">
          <li v-for="item in features" :key="item">
            <el-icon><CircleCheckFilled /></el-icon>
            <span>{{ item }}</span>
          </li>
        </ul>
      </div>
      <p class="brand-foot">码帮智教育智能体平台 · 管理端</p>
    </section>

    <section class="login-panel">
      <div class="login-card">
        <div class="login-head">
          <h2>登录</h2>
          <p>使用老师平台账号登录管理后台</p>
        </div>
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="login-form"
          @submit.prevent="handleLogin"
        >
          <el-form-item label="手机号 / 用户名" prop="username">
            <el-input
              v-model="form.username"
              size="large"
              placeholder="请输入手机号或用户名"
              autocomplete="username"
              clearable
              @keyup.enter="handleLogin"
            >
              <template #prefix>
                <el-icon><User /></el-icon>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              size="large"
              type="password"
              show-password
              placeholder="请输入密码"
              autocomplete="current-password"
              @keyup.enter="handleLogin"
            >
              <template #prefix>
                <el-icon><Lock /></el-icon>
              </template>
            </el-input>
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            class="login-button"
            :loading="loading"
            native-type="submit"
          >
            登 录
          </el-button>
        </el-form>
        <p class="login-agreement">登录即表示同意平台使用规范 · 码帮智</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.login-shell {
  display: flex;
  min-height: 100vh;
  background: var(--bg);
}

.brand-panel {
  position: relative;
  flex: 0 0 46%;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 42px 56px;
  color: #fff;
  overflow: hidden;
  background:
    radial-gradient(circle at 82% 16%, rgba(107, 124, 255, 0.55), transparent 34%),
    radial-gradient(circle at 10% 86%, rgba(59, 130, 246, 0.3), transparent 36%),
    linear-gradient(135deg, #11142a 0%, #151b3a 52%, #0e1730 100%);
}

.brand-panel::after {
  content: "";
  position: absolute;
  width: 460px;
  height: 460px;
  right: -160px;
  bottom: -190px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 50%;
  box-shadow: 0 0 0 42px rgba(255, 255, 255, 0.025), 0 0 0 90px rgba(255, 255, 255, 0.015);
}

.brand-top {
  display: flex;
  align-items: center;
  gap: 12px;
  z-index: 1;
}

.brand-mark {
  width: 42px;
  height: 42px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 12px;
  font-size: 20px;
  font-weight: 700;
  background: linear-gradient(135deg, #7b7cff, #4c8dff);
  box-shadow: 0 8px 24px rgba(91, 108, 255, 0.36);
}

.brand-name {
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.5px;
}

.brand-main {
  z-index: 1;
  max-width: 540px;
}

.eyebrow {
  margin: 0 0 18px;
  color: #9ba9d5;
  font-size: 14px;
  letter-spacing: 2px;
}

.brand-main h1 {
  margin: 0 0 36px;
  font-size: 44px;
  line-height: 1.35;
  font-weight: 600;
  letter-spacing: 1px;
}

.feature-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 26px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.feature-list li {
  display: flex;
  align-items: center;
  gap: 9px;
  color: #d3dcff;
  font-size: 14px;
}

.feature-list .el-icon {
  color: #8ea1ff;
  font-size: 17px;
}

.brand-foot {
  margin: 0;
  color: #65739c;
  font-size: 12px;
  z-index: 1;
}

.login-panel {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px;
}

.login-card {
  width: min(420px, 100%);
  padding: 40px 38px 28px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: var(--panel);
  box-shadow: var(--card-shadow);
}

.login-head {
  margin-bottom: 30px;
}

.login-head h2 {
  margin: 0 0 8px;
  font-size: 26px;
  font-weight: 600;
}

.login-head p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
}

.login-form :deep(.el-form-item) {
  margin-bottom: 22px;
}

.login-form :deep(.el-form-item__label) {
  color: var(--text-2);
  font-size: 13px;
}

.login-button {
  width: 100%;
  height: 44px;
  margin-top: 6px;
  font-size: 15px;
  letter-spacing: 4px;
  background: linear-gradient(90deg, #6572ff, #4a8cff);
  border: 0;
}

.login-button:hover {
  background: linear-gradient(90deg, #7784ff, #5a99ff);
}

.login-agreement {
  margin: 22px 0 0;
  text-align: center;
  color: var(--muted);
  font-size: 12px;
}

@media (max-width: 1100px) {
  .brand-panel {
    flex-basis: 42%;
    padding: 36px;
  }

  .brand-main h1 {
    font-size: 36px;
  }

  .feature-list {
    grid-template-columns: 1fr;
  }
}
</style>
