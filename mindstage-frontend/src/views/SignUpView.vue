<template>
  <div class="login-container">
    <h1>회원가입</h1>
    <form @submit.prevent="handleSignUp">
      <div class="form-group">
        <label for="email">이메일</label>
        <div class="email-input" style="display: flex; gap: 10px;">
          <input type="email" id="email" v-model="form.email" required placeholder="user@example.com" />
          <button type="button" @click="checkEmail" :disabled="!form.email || checkingEmail" class="secondary" style="width: auto; white-space: nowrap;">
            {{ checkingEmail ? '확인 중...' : '중복 확인' }}
          </button>
        </div>
        <div v-if="emailCheckMsg" :class="{ 'message success': emailAvailable, 'message error': !emailAvailable }" style="margin-top: 10px; padding: 8px; font-size: 14px; margin-bottom: 0;">
          {{ emailCheckMsg }}
        </div>
      </div>
      
      <div class="form-group">
        <label for="name">이름</label>
        <input type="text" id="name" v-model="form.name" required placeholder="홍길동" />
      </div>

      <div class="form-group">
        <label for="password">비밀번호</label>
        <input type="password" id="password" v-model="form.password" required 
               placeholder="영문, 숫자, 특수문자 포함 8자 이상" />
      </div>

      <div v-if="error" class="message error">{{ error }}</div>
      
      <button type="submit" :disabled="loading" style="width: 100%; margin-top: 10px;">
        {{ loading ? '가입 중...' : '회원가입' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue';
import { authApi } from '@/api/auth';
import { useRouter } from 'vue-router';

const router = useRouter();
const form = reactive({
  email: '',
  password: '',
  name: ''
});

const loading = ref(false);
const error = ref('');
const emailAvailable = ref(false);
const emailCheckMsg = ref('');
const checkingEmail = ref(false); // 이메일 중복 확인 상태

// 이메일 중복 확인
const checkEmail = async () => {
  if (!form.email) {
    alert('이메일을 입력해주세요.');
    return;
  }
  
  // 이메일 형식 검사
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(form.email)) {
    emailAvailable.value = false;
    emailCheckMsg.value = '유효한 이메일 형식이 아닙니다.';
    return;
  }

  checkingEmail.value = true;
  emailCheckMsg.value = '';
  
  try {
    const response = await authApi.checkEmail(form.email);
    console.log('중복 확인 응답:', response);

    // 응답 데이터 구조 처리
    // 실제 데이터는 response.data.data에 있을 수 있음 (공통 응답 래퍼 사용 시)
    const responseData = response.data;
    
    // 1. response.data 자체가 boolean인 경우 (직접 반환)
    // 2. response.data.data가 boolean인 경우 (공통 응답 래퍼)
    const isAvailable = responseData === true || 
                       responseData === 'true' || 
                       (responseData && responseData.data === true);

    if (isAvailable) {
      emailAvailable.value = true;
      emailCheckMsg.value = '사용 가능한 이메일입니다.';
    } else {
      emailAvailable.value = false;
      emailCheckMsg.value = '이미 사용 중인 이메일입니다.';
    }
  } catch (err) {
    console.error('중복 확인 에러:', err);
    emailAvailable.value = false;
    if (err.response && err.response.status === 409) {
      emailCheckMsg.value = '이미 사용 중인 이메일입니다.';
    } else {
      emailCheckMsg.value = '확인 중 오류가 발생했습니다.';
    }
  } finally {
    checkingEmail.value = false;
  }
};

const handleSignUp = async () => {
  if (!emailAvailable.value) {
    alert('이메일 중복 확인을 해주세요.');
    return;
  }
  
  loading.value = true;
  error.value = '';
  
  try {
    const response = await authApi.signUp(form);
    if (response.status === 200) {
      alert('회원가입이 완료되었습니다. 로그인해주세요.');
      router.push('/login');
    }
  } catch (err) {
    if (err.response && err.response.data && err.response.data.message) {
      error.value = err.response.data.message;
    } else {
      error.value = '회원가입 중 오류가 발생했습니다.';
    }
  } finally {
    loading.value = false;
  }
};
</script>

<style scoped>
/* Scoped styles removed in favor of global styles */
</style>

