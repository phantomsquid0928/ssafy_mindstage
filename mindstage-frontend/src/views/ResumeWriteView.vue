<template>
  <div class="resume-write-container">
    <div v-if="loading">로딩 중...</div>
    <div v-else-if="!jobPosting">
      해당 채용 공고를 찾을 수 없습니다.
    </div>
    <div v-else>
      <h2>{{ jobPosting.companyName }} - {{ jobPosting.part }} 자소서 작성</h2>
      
      <form @submit.prevent="submitResume">
        <div v-for="(q, index) in jobPosting.questionResponseDtos" :key="q.questionId" class="question-block">
          <label class="question-label">Q{{ index + 1 }}. {{ q.question }}</label>
          <p class="limit-info">(최대 {{ q.limit }}자)</p>
          <textarea 
            v-model="answers[q.questionId]" 
            :maxlength="q.limit"
            rows="5"
            placeholder="답변을 입력하세요 (최소 10자 이상)"
            required
          ></textarea>
          <p class="char-count">현재: {{ answers[q.questionId]?.length || 0 }}자</p>
        </div>

        <div class="btn-group">
          <button type="submit" :disabled="submitting">제출하기</button>
          <button type="button" @click="$router.back()" class="cancel-btn">취소</button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { jobPostingApi, resumeApi } from '@/api/resume';

const route = useRoute();
const router = useRouter();
const jobPostingId = Number(route.params.jobPostingId);

const jobPosting = ref(null);
const answers = ref({});
const loading = ref(true);
const submitting = ref(false);

onMounted(async () => {
  try {
    const response = await jobPostingApi.getAllJobPostings();
    if (response.data && response.data.success) {
      const allPostings = response.data.data;
      jobPosting.value = allPostings.find(p => p.jobPostingId === jobPostingId);
      
      if (jobPosting.value && jobPosting.value.questionResponseDtos) {
        jobPosting.value.questionResponseDtos.forEach(q => {
          answers.value[q.questionId] = '';
        });
      }
    }
  } catch (error) {
    console.error('공고 로드 실패', error);
  } finally {
    loading.value = false;
  }
});

const submitResume = async () => {
  if (!confirm('제출하시겠습니까? 수정이 불가능할 수 있습니다.')) return;
  
  submitting.value = true;
  
  const answerRequestDtos = Object.keys(answers.value).map(qId => ({
    questionId: Number(qId),
    content: answers.value[qId]
  }));

  const payload = {
    jobPostingId: jobPostingId,
    answerRequestDtos: answerRequestDtos
  };

  try {
    const response = await resumeApi.registerResume(payload);
    if (response.data && response.data.success) {
      alert('자소서가 성공적으로 등록되었습니다.');
      router.push('/resume');
    } else {
      alert(response.data.message || '등록 실패');
    }
  } catch (error) {
    const msg = error.response?.data?.message || '등록 중 오류 발생';
    alert(msg);
  } finally {
    submitting.value = false;
  }
};
</script>

<style scoped>
.resume-write-container {
  max-width: 800px;
  margin: 0 auto;
}
.question-block {
  margin-bottom: 2rem;
  padding: 1rem;
  background: #f9f9f9;
  border-radius: 8px;
}
.question-label {
  font-weight: bold;
  display: block;
  margin-bottom: 0.5rem;
}
.limit-info {
  font-size: 0.8rem;
  color: #666;
  margin-bottom: 0.5rem;
}
textarea {
  width: 100%;
  padding: 0.5rem;
  border: 1px solid #ccc;
  border-radius: 4px;
  resize: vertical;
}
.char-count {
  text-align: right;
  font-size: 0.8rem;
  color: #888;
}
.btn-group {
  display: flex;
  gap: 1rem;
  justify-content: center;
}
button {
  padding: 0.75rem 1.5rem;
  cursor: pointer;
  border-radius: 4px;
  border: none;
}
button[type="submit"] {
  background-color: #007bff;
  color: white;
}
.cancel-btn {
  background-color: #6c757d;
  color: white;
}
</style>

