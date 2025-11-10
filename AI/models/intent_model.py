import torch
import torch.nn as nn
from kobert_transformers import get_tokenizer
import re

# ⚠️ 양자화 모델은 CPU 전용!
device = torch.device("cpu")

class BertClassifier(nn.Module):
    def __init__(self, 
                 bert,
                 hidden_size: int = 768,
                 num_classes: int = 5,
                 dr_rate: float = 0.3,
                 class_weights: torch.Tensor | None = None):
        super().__init__()
        self.bert = bert
        self.dropout = nn.Dropout(p=dr_rate) if dr_rate and dr_rate > 0 else nn.Identity()
        self.classifier = nn.Linear(hidden_size, num_classes)
        self.loss_fn = nn.CrossEntropyLoss(weight=class_weights) if class_weights is not None else nn.CrossEntropyLoss()
    
    def forward(self,
                input_ids: torch.Tensor,
                attention_mask: torch.Tensor | None = None,
                token_type_ids: torch.Tensor | None = None,
                labels: torch.Tensor | None = None):
        
        outputs = self.bert(input_ids=input_ids,
                            attention_mask=attention_mask,
                            token_type_ids=token_type_ids)
        
        if hasattr(outputs, "pooler_output") and outputs.pooler_output is not None:
            pooled = outputs.pooler_output
        else:
            pooled = outputs[0][:, 0]

        logits = self.classifier(self.dropout(pooled))

        if labels is not None:
            loss = self.loss_fn(logits, labels)
            return logits, loss
        return logits, None

def load_quantized_model(model_path, label_map_path):
    """양자화된 모델과 라벨 매핑 로드 (CPU 전용)"""
    
    print("⚠️  양자화 모델은 CPU에서만 실행됩니다.")
    print("💡 GPU를 사용하려면 원본 모델(model.pt)을 사용하세요.\n")
    
    # 라벨 매핑 로드
    label_map = {}
    with open(label_map_path, 'r', encoding='utf-8') as f:
        for line in f:
            idx, label = line.strip().split('\t')
            label_map[int(idx)] = label
    
    # 양자화된 모델 직접 로드 (모델 클래스 정의 불필요!)
    print("양자화 모델 로드 중...")
    # Ensure pickled class alias resolves if the model was saved under __main__.BertClassifier
    try:
        import sys as _sys
        main_mod = _sys.modules.get('__main__')
        if main_mod is not None and not hasattr(main_mod, 'BertClassifier'):
            setattr(main_mod, 'BertClassifier', BertClassifier)
    except Exception:
        pass
    try:
        model = torch.load(model_path, map_location='cpu')
    except AttributeError as e:
        # Retry after forcing alias again (in case of late import contexts)
        import sys as _sys
        main_mod = _sys.modules.get('__main__')
        if main_mod is not None and not hasattr(main_mod, 'BertClassifier'):
            setattr(main_mod, 'BertClassifier', BertClassifier)
        model = torch.load(model_path, map_location='cpu')
    model.eval()
    
    print("✓ 모델 로드 완료 (CPU 모드)\n")
    return model, label_map


def split_sentences(text):
    """문단을 문장으로 분리"""
    # 줄바꿈 제거 및 공백 정리
    text = re.sub(r'\s+', ' ', text.strip())
    
    # 문장 분리 (마침표, 물음표, 느낌표 기준)
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    # 빈 문장 제거
    sentences = [s.strip() for s in sentences if s.strip()]
    
    return sentences


@torch.no_grad()
def predict_intent(model, tokenizer, sentence, label_map, max_len=502):
    """단일 문장의 의도 예측"""
    model.eval()
    
    # 토크나이징
    encoding = tokenizer(
        sentence,
        padding='max_length',
        truncation=True,
        max_length=max_len,
        return_tensors='pt'
    )
    
    # CPU에서 실행 (.to(device) 불필요 - 이미 CPU)
    input_ids = encoding['input_ids']
    attention_mask = encoding['attention_mask']
    token_type_ids = encoding.get('token_type_ids')
    
    # 예측
    logits, _ = model(input_ids, attention_mask, token_type_ids)
    probs = torch.softmax(logits, dim=1)
    pred_idx = torch.argmax(probs, dim=1).item()
    confidence = probs[0][pred_idx].item()
    
    return label_map[pred_idx], confidence, probs[0].numpy()


def analyze_paragraph(model, tokenizer, paragraph, label_map):
    """문단 전체 분석"""
    sentences = split_sentences(paragraph)
    
    print("=" * 80)
    print("📝 문단 분석 결과")
    print("=" * 80)
    print(f"\n총 {len(sentences)}개의 문장이 발견되었습니다.\n")
    
    results = []
    
    for i, sentence in enumerate(sentences, 1):
        intent, confidence, probs = predict_intent(model, tokenizer, sentence, label_map)
        results.append({
            'sentence_num': i,
            'sentence': sentence,
            'intent': intent,
            'confidence': confidence,
            'probabilities': probs
        })
        
        print(f"[문장 {i}]")
        print(f"내용: {sentence}")
        print(f"분류: {intent} (확신도: {confidence:.2%})")
        
        # 모든 클래스별 확률 출력
        print("세부 확률:")
        for idx, prob in enumerate(probs):
            print(f"  - {label_map[idx]}: {prob:.2%}")
        print("-" * 80)
    
    return results


def print_summary(results):
    """요약 통계 출력"""
    print("\n" + "=" * 80)
    print("📊 분석 요약")
    print("=" * 80)
    
    intent_counts = {}
    for result in results:
        intent = result['intent']
        intent_counts[intent] = intent_counts.get(intent, 0) + 1
    
    print("\n의도별 문장 수:")
    for intent, count in sorted(intent_counts.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / len(results)) * 100
        print(f"  {intent}: {count}개 ({percentage:.1f}%)")
    
    avg_confidence = sum(r['confidence'] for r in results) / len(results)
    print(f"\n평균 확신도: {avg_confidence:.2%}")


# 메인 실행 코드
if __name__ == "__main__":
    print("="*80)
    print("🚀 양자화 KoBERT 모델 추론 (CPU 최적화)")
    print("="*80)
    print()
    
    # 모델 및 토크나이저 로드
    MODEL_PATH = "ai/v1_code/using_custom_models/model_intent_quantized.pt"
    LABEL_MAP_PATH = "ai/v1_code/using_custom_models/label_map.txt"
    
    print("모델을 로드하는 중...")
    tokenizer = get_tokenizer()
    model, label_map = load_quantized_model(MODEL_PATH, LABEL_MAP_PATH)
    
    # 분석할 문단
    sentence = """
    최근에는 'VR 기반 면접 AI 분석 시스템'을 직접 구현하며
    데이터 수집부터 모델 학습까지의 전 과정을 수행했습니다.
    AI-Hub 면접 데이터셋을 가공하고, KoBERT 모델을 fine-tuning하여
    지원자의 답변을 5대 NCS 역량(Communication, Integrity, Adaptability, Teamwork, Job Competency) 으로 분류했습니다.

    또한 FastAPI와 LangChain을 이용해 GPT API와 연동한 면접 피드백 자동 생성 시스템을 개발하며
    AI가 단순한 분석 도구가 아닌 경험을 개선하는 서비스가 될 수 있음을 실감했습니다.
    이 경험을 통해 데이터 분석과 AI 서비스 기획, 그리고 사용자 경험을 연결하는 시각을 키웠습니다.
    """
    
    # 분석 실행
    results = analyze_paragraph(model, tokenizer, sentence, label_map)
    
    # 요약 출력
    print_summary(results)
    
    print("\n" + "="*80)
    print("💡 팁:")
    print("  - 양자화 모델은 원본 대비 약 4배 작고 2-3배 빠릅니다")
    print("  - CPU에서 최적화되어 있어 GPU 없이도 빠른 추론 가능")
    print("  - FastAPI 등 프로덕션 배포에 적합합니다")
    print("="*80)