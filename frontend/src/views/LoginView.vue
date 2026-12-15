<script setup>
import { computed, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { PLATFORM_BASE_URL, PLATFORM_LIVE } from '@/config/endpoints'
import { ROLE, ROLE_LABELS } from '@/config/roles'
import { MOCK_LOGIN_HINT } from '@/mocks/handlers/auth'
import { useAuthStore } from '@/stores'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

/** 老师平台登录字段实测为 mobile + password（空提交返回「用户名密码不能为空！」）。 */
const mobile = ref('')
const password = ref('')
const formError = ref('')

const isMock = computed(() => auth.isMockMode)
const usesPlatform = computed(() => PLATFORM_LIVE)
const canSubmit = computed(() => mobile.value.trim() && password.value && !auth.loading)

const mockRoles = [ROLE.STUDENT, ROLE.TEACHER, ROLE.SALES, ROLE.ADMIN]

function landingRoute() {
  const redirect = route.query.redirect
  if (typeof redirect === 'string' && redirect.startsWith('/')) return redirect
  // 后台业务页已迁到 5180 独立应用；主站登录成功后统一回个人主页。
  // 不能再跳已删除的 admin-dashboard，否则 token 已保存但页面停在登录页。
  return { name: 'home' }
}

async function submit() {
  formError.value = ''
  if (!canSubmit.value) {
    formError.value = '请输入老师平台手机号与密码'
    return
  }

  try {
    await auth.login({ mobile: mobile.value.trim(), password: password.value })
  } catch (error) {
    // 平台业务错误（如「该用户不存在！」「密码不正确」）直接展示原文，不做二次改写。
    formError.value = error?.message || '登录失败，请稍后重试'
    return
  }

  password.value = ''
  try {
    await router.replace(landingRoute())
  } catch (error) {
    // 登录已经成功，跳转异常不能被误报成账号或密码错误。
    formError.value = '登录成功，但页面跳转失败，请刷新页面重试'
    console.error('[login] navigate after login failed', error)
  }
}

/** 仅 mock 模式可用：跳过网络，直接进入某个演示身份。 */
function quickLogin(role) {
  auth.applyMockLogin(role)
  router.replace({ name: 'home' })
}
</script>

<template>
  <section class="login">
    <div class="login__card">
      <aside class="intro">
        <RouterLink to="/" class="intro__brand">
          <span class="intro__mark" aria-hidden="true">码</span>
          <span>码帮智 <b>AI</b></span>
        </RouterLink>

        <h1 class="intro__title">用老师平台的账号<br />开启 AI 学习助手</h1>
        <p class="intro__desc">
          本平台不单独注册账号。直接使用你在老师平台已授权的账号登录，
          课程与学习数据来自原平台，这里额外提供智能客服、课程助教、练习批改与学情分析。
        </p>

        <ul class="intro__list">
          <li>同一账号，无需重复注册与绑定</li>
          <li>课程列表实时读取老师平台授权数据</li>
          <li>本平台只保存登录凭证，不保存你的密码</li>
        </ul>
      </aside>

      <div class="form-wrap">
        <h2 class="form__title">账号登录</h2>
        <p class="form__sub">
          直接用老师平台账号登录，本站核验后签发访问令牌（无需注册、不跳转平台）。
        </p>

        <form class="form" novalidate @submit.prevent="submit">
          <label class="field">
            <span class="field__label">老师平台手机号</span>
            <input
              v-model="mobile"
              class="field__input"
              type="tel"
              name="mobile"
              inputmode="numeric"
              autocomplete="username"
              placeholder="请输入老师平台登录手机号"
              :disabled="auth.loading"
            />
          </label>

          <label class="field">
            <span class="field__label">密码</span>
            <input
              v-model="password"
              class="field__input"
              type="password"
              name="password"
              autocomplete="current-password"
              placeholder="请输入密码"
              :disabled="auth.loading"
            />
          </label>

          <p v-if="formError" class="form__error" role="alert">{{ formError }}</p>

          <button type="submit" class="btn btn--primary form__submit" :disabled="!canSubmit">
            {{ auth.loading ? '正在登录…' : '登录' }}
          </button>
        </form>

        <div v-if="isMock" class="mock">
          <p class="mock__title">演示模式（Mock）</p>
          <p class="mock__line">
            演示账号 <code>{{ MOCK_LOGIN_HINT.username }}</code> ·
            密码 <code>{{ MOCK_LOGIN_HINT.secret }}</code>
          </p>
          <div class="mock__roles">
            <button
              v-for="role in mockRoles"
              :key="role"
              type="button"
              class="mock__role"
              @click="quickLogin(role)"
            >
              以{{ ROLE_LABELS[role] }}身份进入
            </button>
          </div>
          <p class="mock__hint">演示身份仅用于查看权限展示，不代表真实授权。</p>
        </div>

        <p v-else-if="usesPlatform" class="form__note">
          登录请求由本站后端转发老师平台 <code>{{ PLATFORM_BASE_URL }}</code> 核实，
          成功后签发本站访问令牌；平台凭证只在服务端使用，不写入浏览器。
        </p>

        <p class="form__foot">
          忘记密码或账号异常？请先到老师平台处理。
          <RouterLink to="/" class="form__link">返回首页</RouterLink>
        </p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.login {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: var(--sp-5);
}

.login__card {
  width: 100%;
  max-width: 920px;
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
  overflow: hidden;
}

.intro {
  padding: var(--sp-7);
  background:
    radial-gradient(700px 320px at 0% 0%, var(--brand-100), transparent 60%),
    radial-gradient(500px 280px at 90% 90%, #e6f7f4, transparent 60%),
    var(--surface-2);
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.intro__brand {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 15px;
  font-weight: 600;
}

.intro__brand b {
  color: var(--brand-600);
}

.intro__mark {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
  font-size: 14px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.intro__title {
  margin-top: var(--sp-3);
  font-size: 26px;
  line-height: 1.35;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.intro__desc {
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.8;
  max-width: 42ch;
}

.intro__list {
  margin: var(--sp-3) 0 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  font-size: 13px;
  color: var(--text-muted);
}

.intro__list li {
  display: flex;
  gap: var(--sp-2);
  align-items: flex-start;
}

.intro__list li::before {
  content: '✓';
  color: var(--success-600);
  font-weight: 700;
  line-height: 1.6;
}

.form-wrap {
  padding: var(--sp-7);
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.form__title {
  font-size: 20px;
  font-weight: 650;
  letter-spacing: -0.01em;
}

.form__sub {
  font-size: 13px;
  color: var(--text-muted);
}

.form {
  margin-top: var(--sp-4);
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field__label {
  font-size: 13px;
  color: var(--text-muted);
}

.field__input {
  height: 40px;
  padding: 0 var(--sp-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 14px;
  color: var(--text);
  transition: border-color 0.15s ease;
}

.field__input:focus {
  outline: none;
  border-color: var(--brand-500);
  box-shadow: 0 0 0 3px var(--brand-100);
}

.field__input:disabled {
  background: var(--surface-3);
}

.form__error {
  font-size: 13px;
  color: var(--danger-600);
  background: var(--danger-100);
  border-radius: var(--radius-sm);
  padding: var(--sp-2) var(--sp-3);
}

.form__submit {
  height: 42px;
  margin-top: var(--sp-1);
}

.mock {
  margin-top: var(--sp-4);
  padding: var(--sp-3);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.mock__title {
  font-size: 12px;
  font-weight: 600;
  color: var(--brand-700);
}

.mock__line {
  margin-top: var(--sp-1);
  font-size: 12px;
  color: var(--text-muted);
}

.mock__line code {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 0 4px;
}

.mock__roles {
  margin-top: var(--sp-2);
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: var(--sp-1);
}

.mock__role {
  height: 30px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
}

.mock__role:hover {
  border-color: var(--brand-500);
  color: var(--brand-600);
}

.mock__hint {
  margin-top: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}

.form__note {
  margin-top: var(--sp-4);
  font-size: 12px;
  color: var(--text-faint);
  line-height: 1.7;
}

.form__note code {
  background: var(--surface-3);
  border-radius: 4px;
  padding: 0 4px;
}

.form__foot {
  margin-top: var(--sp-4);
  padding-top: var(--sp-3);
  border-top: 1px dashed var(--border);
  font-size: 12px;
  color: var(--text-faint);
}

.form__link {
  color: var(--brand-600);
  margin-left: var(--sp-1);
}

@media (max-width: 860px) {
  .login__card {
    grid-template-columns: 1fr;
    max-width: 480px;
  }
  .intro {
    padding: var(--sp-5);
  }
  .intro__title {
    font-size: 22px;
  }
  .intro__list {
    display: none;
  }
  .form-wrap {
    padding: var(--sp-5);
  }
}
</style>
