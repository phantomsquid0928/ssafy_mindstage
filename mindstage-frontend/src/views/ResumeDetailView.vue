<template>
  <div class="resume-detail-container card">
    <div v-if="loading" class="loading">로딩 중...</div>
    <div v-else-if="error" class="message error">{{ error }}</div>
    <div v-else-if="!resume" class="empty message">자소서를 찾을 수 없습니다.</div>
    <div v-else>
      <div class="header">
        <h1>{{ companyName }}</h1>
        <div class="sub-info">
          <span class="part-badge">{{ part }}</span>
          <span class="date" v-if="resume.resumeCreatedAt">작성일: {{ formatDate(resume.resumeCreatedAt) }}</span>
        </div>
      </div>

      <div class="content">
        <!-- 디버깅을 위해 데이터가 없을 경우 메시지 표시 -->
        <div v-if="!resume.answers || resume.answers.length === 0" class="no-content message">
          질문 및 답변 내용이 없습니다. <br>
          (데이터 구조 확인 필요: {{ Object.keys(resume) }})
        </div>
        
        <div v-for="(item, index) in resume.answers" :key="index" class="question-item">
          <div class="question">
            <h4>Q{{ index + 1 }}. {{ item.question }}</h4>
          </div>
          <div class="answer">
            {{ item.answer }}
          </div>
        </div>
      </div>
      
      <div class="btn-group" style="justify-content: center;">
        <button @click="$router.back()" class="secondary">목록으로</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import { resumeApi } from '@/api/resume';

const route = useRoute();
const resumeId = route.params.resumeId;

const resume = ref(null);
const loading = ref(true);
const error = ref('');
const companyName = ref('');
const part = ref('');

const fetchResumeDetail = async () => {
  loading.value = true;
  error.value = '';
  try {
    const response = await resumeApi.getResumeDetail(resumeId);
    if (response.data && response.data.success) {
      console.log('자소서 상세 데이터:', response.data.data); // 데이터 구조 확인용 로그
      resume.value = response.data.data;
    } else {
      error.value = response.data.message || '자소서를 불러오지 못했습니다.';
    }
  } catch (err) {
    console.error('자소서 상세 조회 에러:', err);
    error.value = '자소서를 불러오는 중 오류가 발생했습니다.';
  } finally {
    loading.value = false;
  }
};

const formatDate = (dateStr) => {
  if (!dateStr) return '';
  return new Date(dateStr).toLocaleDateString();
};

onMounted(() => {
  companyName.value = route.query.companyName || '';
  part.value = route.query.part || '';
  fetchResumeDetail();
});
</script>

<style scoped>
.resume-detail-container {
  max-width: 900px;
  margin: 0 auto;
}

.header {
  border-bottom: 2px solid #667eea;
  padding-bottom: 1rem;
  margin-bottom: 2rem;
}

.header h1 {
  margin: 0 0 0.5rem 0;
  color: #333;
  font-size: 28px;
}

.sub-info {
  color: #666;
  font-size: 0.95rem;
  display: flex;
  gap: 15px;
  align-items: center;
}

.part-badge {
    background: #e7f3ff;
    color: #007bff;
    padding: 4px 10px;
    border-radius: 20px;
    font-weight: 600;
    font-size: 0.85rem;
}

.question-item {
  background: #f8f9fa;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 25px;
  border-left: 4px solid #667eea;
  box-shadow: 0 2px 5px rgba(0,0,0,0.05);
}

.question h4 {
  color: #2c3e50;
  margin-top: 0;
  font-size: 1.1rem;
  line-height: 1.4;
}

.answer {
  white-space: pre-wrap;
  line-height: 1.7;
  color: #444;
  background-color: #fff;
  padding: 15px;
  border: 1px solid #e0e0e0;
  border-radius: 6px;
  margin-top: 15px;
}
</style>

