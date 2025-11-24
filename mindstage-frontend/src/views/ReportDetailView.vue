<template>
  <div class="report-detail-container card">
    <div v-if="loading" class="loading">리포트 분석 중...</div>
    <div v-else-if="!report" class="message error">
      리포트를 불러올 수 없습니다.
    </div>
    <div v-else>
      <header class="report-header">
        <h1>면접 분석 결과</h1>
        <div class="total-comment">
          <h3>총평</h3>
          <p>{{ report.comment }}</p>
        </div>
      </header>

      <section class="scores-section">
        <h3>영역별 분석 (내 점수 vs 평균)</h3>
        <div class="chart-container">
          <div v-for="(score, key) in report.myScores" :key="key" class="score-row">
            <div class="label">{{ key }}</div>
            <div class="bar-area">
              <div class="bar-group">
                 <span class="bar-label">나</span>
                 <div class="bar-bg">
                    <div class="bar-fill my" :style="{ width: score + '%' }">
                      <span class="score-text">{{ score }}</span>
                    </div>
                 </div>
              </div>
              <div class="bar-group">
                 <span class="bar-label">평균</span>
                 <div class="bar-bg">
                    <div class="bar-fill avg" :style="{ width: (report.averageScores[key] || 0) + '%' }">
                      <span class="score-text">{{ report.averageScores[key] }}</span>
                    </div>
                 </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="qna-section">
        <h3>상세 질의응답</h3>
        <div v-for="(item, index) in report.qnaList" :key="index" class="question-item">
          <div class="question">
            <span class="q-badge">Q</span>
            {{ item.question || item.relatedQuestion }}
            <span v-if="item.relatedQuestion" class="tail-badge">꼬리질문</span>
          </div>
          <div class="answer">
            <span class="a-badge">A</span>
            {{ item.answer }}
          </div>
          <div class="labels" v-if="item.labels && item.labels.length">
            <span v-for="label in item.labels" :key="label" class="label-tag">#Label_{{ label }}</span>
          </div>
        </div>
      </section>
      
      <section class="heartbeat-section" v-if="report.heartBeats && report.heartBeats.length">
        <h3>심박수 추이</h3>
        <div class="bpm-stats message success">
          최대: <strong>{{ Math.max(...report.heartBeats) }}</strong> BPM / 
          최소: <strong>{{ Math.min(...report.heartBeats) }}</strong> BPM / 
          평균: <strong>{{ Math.round(report.heartBeats.reduce((a,b)=>a+b,0) / report.heartBeats.length) }}</strong> BPM
        </div>
      </section>

      <div class="btn-group" style="justify-content: center; margin-top: 30px;">
        <button @click="$router.back()" class="secondary">목록으로</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import { reportApi } from '@/api/report';

const route = useRoute();
const reportId = route.params.reportId;
const report = ref(null);
const loading = ref(true);

onMounted(async () => {
  try {
    const response = await reportApi.getReportDetail(reportId);
    if (response.data && response.data.success) {
      report.value = response.data.data;
    }
  } catch (error) {
    console.error('리포트 상세 조회 실패', error);
  } finally {
    loading.value = false;
  }
});
</script>

<style scoped>
.report-detail-container {
  max-width: 900px;
  margin: 0 auto;
}

.total-comment {
  background: #eef2f5;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 30px;
  border-left: 4px solid #6c757d;
}

.total-comment h3 {
  margin-top: 0;
  color: #444;
}

.total-comment p {
  line-height: 1.6;
  color: #333;
}

.scores-section, .qna-section, .heartbeat-section {
  margin-bottom: 40px;
}

.score-row {
  display: flex;
  margin-bottom: 15px;
  align-items: center;
}

.label {
  width: 80px;
  font-weight: 600;
  color: #444;
}

.bar-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bar-group {
  display: flex;
  align-items: center;
  gap: 10px;
}

.bar-label {
  font-size: 0.8rem;
  color: #777;
  width: 30px;
  text-align: right;
}

.bar-bg {
  background: #eee;
  height: 18px;
  border-radius: 10px;
  overflow: hidden;
  flex: 1;
  position: relative;
}

.bar-fill {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding-right: 8px;
  font-size: 0.75rem;
  color: white;
  transition: width 1s ease-in-out;
  font-weight: 600;
}

.bar-fill.my { 
  background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); 
}

.bar-fill.avg { 
  background-color: #6c757d; 
  opacity: 0.7; 
}

.question { 
  font-weight: 600; 
  margin-bottom: 10px; 
  display: flex;
  align-items: flex-start;
  line-height: 1.4;
}

.tail-badge { 
  background: #ffc107; 
  font-size: 0.7rem; 
  padding: 2px 6px; 
  border-radius: 4px; 
  margin-left: 8px; 
  color: #333;
  white-space: nowrap;
}

.q-badge, .a-badge { 
  display: inline-block; 
  min-width: 24px; 
  height: 24px; 
  text-align: center; 
  line-height: 24px; 
  border-radius: 50%; 
  color: white; 
  margin-right: 10px; 
  font-size: 0.8rem;
  flex-shrink: 0;
}

.q-badge { background-color: #333; }
.a-badge { background-color: #28a745; }

.answer { 
  margin-bottom: 10px; 
  color: #444; 
  line-height: 1.6;
  display: flex;
  align-items: flex-start;
}

.labels {
  margin-top: 10px;
  padding-left: 34px;
}

.label-tag { 
  background: #e9ecef; 
  padding: 4px 8px; 
  border-radius: 12px; 
  font-size: 0.8rem; 
  margin-right: 6px; 
  color: #495057; 
  display: inline-block;
  margin-bottom: 4px;
}
</style>

