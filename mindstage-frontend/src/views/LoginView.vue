<template>
  <div class="login-container">
    <h1>로그인</h1>
    <form @submit.prevent="handleLogin">
      <div class="form-group">
        <label for="email">이메일</label>
        <input type="email" id="email" v-model="email" required placeholder="user@example.com" />
      </div>
      <div class="form-group">
        <label for="password">비밀번호</label>
        <input type="password" id="password" v-model="password" required />
      </div>
      <div v-if="error" class="message error">{{ error }}</div>
      <button type="submit" :disabled="loading" style="width: 100%;">
        {{ loading ? '로그인 중...' : '로그인' }}
      </button>
    </form>
    <p class="link">
      계정이 없으신가요? <router-link to="/signup">회원가입</router-link>
    </p>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import { useAuthStore } from '@/stores/auth';
import { useRouter } from 'vue-router';

const email = ref('');
const password = ref('');
const loading = ref(false);
const error = ref('');

const authStore = useAuthStore();
const router = useRouter();

const handleLogin = async () => {
  loading.value = true;
  error.value = '';
  try {
    await authStore.login(email.value, password.value);
    router.push('/');
  } catch (err) {
    if (err.response && err.response.data && err.response.data.message) {
      error.value = err.response.data.message;
    } else {
      error.value = '로그인에 실패했습니다. 이메일과 비밀번호를 확인해주세요.';
    }
  } finally {
    loading.value = false;
  }
};
</script>

<style scoped>
.link {
  margin-top: 20px;
  text-align: center;
  color: #666;
}

.link a {
  color: #667eea;
  text-decoration: none;
  font-weight: 600;
}

.link a:hover {
  text-decoration: underline;
}
</style>

