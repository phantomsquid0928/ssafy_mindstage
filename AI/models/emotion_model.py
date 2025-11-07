# infer_quantized_kobert_sentiment.py
# - 동적 양자화(.pt) 모델 로드하여 문장 단위 감정 추론
# - CPU 전용 (quantized model은 CPU에서 효과적)

import re, numpy as np, torch
from kobert_transformers import get_tokenizer
import torch.nn as nn

# ===== 0) 환경/라벨 =====
DEVICE  = torch.device("cpu")   # 동적 양자화 모델은 CPU 추론 권장
MAX_LEN = 256

LABEL2ID = {'uncertain': 0, 'negative': 1, 'positive': 2}
ID2LABEL = {v: k for k, v in LABEL2ID.items()}

MODEL_PATH = "ai/v1_code/using_custom_models/model_sentiment_quantized.pt"

class BertClassifier(nn.Module):
    def __init__(self, bert, hidden_size=768, num_classes=3, dr_rate=0.3, class_weights=None):
        super().__init__()
        self.bert = bert
        self.dropout = nn.Dropout(p=dr_rate) if dr_rate and dr_rate > 0 else nn.Identity()
        self.classifier = nn.Linear(hidden_size, num_classes)
        self.loss_fn = nn.CrossEntropyLoss(weight=class_weights) if class_weights is not None else nn.CrossEntropyLoss()

    def forward(self, input_ids, attention_mask=None, token_type_ids=None, labels=None):
        out = self.bert(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
        pooled = out.pooler_output if getattr(out, "pooler_output", None) is not None else out[0][:, 0]
        logits = self.classifier(self.dropout(pooled))
        if labels is not None:
            loss = self.loss_fn(logits, labels)
            return logits, loss
        return logits, None
# ===== 1) 문장 분할 =====
def split_sentences(paragraph: str):
    lines = [s.strip() for s in paragraph.strip().splitlines() if s.strip()]
    sents = []
    for line in lines:
        pieces = re.split(r'(?<=[\.!?])\s+|(?<=다\.)\s+|(?<=요\.)\s+|(?<=,)\s+', line)
        sents += [p.strip() for p in pieces if p and p.strip()]
    return sents

# ===== 2) 모델/토크나이저 로드 =====
print("[Load] tokenizer …")
tokenizer = get_tokenizer()

print(f"[Load] quantized model from: {MODEL_PATH}")
# 전체 모듈로 저장한 양자화 모델은 torch.load로 바로 불러와 사용
# If the model was saved with class defined in __main__, ensure alias exists for unpickling
try:
    import sys as _sys
    main_mod = _sys.modules.get('__main__')
    if main_mod is not None and not hasattr(main_mod, 'BertClassifier'):
        setattr(main_mod, 'BertClassifier', BertClassifier)
except Exception:
    pass
try:
    model = torch.load(MODEL_PATH, map_location=DEVICE)
except AttributeError:
    # Retry after setting alias again
    import sys as _sys
    main_mod = _sys.modules.get('__main__')
    if main_mod is not None and not hasattr(main_mod, 'BertClassifier'):
        setattr(main_mod, 'BertClassifier', BertClassifier)
    model = torch.load(MODEL_PATH, map_location=DEVICE)
model.eval()

# ===== 3) 예측 함수 =====
@torch.no_grad()
def predict_sentences(sent_list):
    results, probs_all = [], []
    for sent in sent_list:
        enc = tokenizer(
            sent,
            padding="max_length",
            truncation=True,
            max_length=MAX_LEN,
            return_tensors="pt",
            return_token_type_ids=True
        )
        input_ids      = enc["input_ids"].to(DEVICE)
        attention_mask = enc["attention_mask"].to(DEVICE)
        token_type_ids = enc.get("token_type_ids", attention_mask.new_zeros(attention_mask.size())).to(DEVICE)

        out = model(input_ids, attention_mask, token_type_ids)
        # 양자화 모델의 forward가 (logits, loss) 또는 logits 하나만 반환할 수 있으니 안전 처리
        logits = out[0] if isinstance(out, (tuple, list)) else out

        prob = torch.softmax(logits, dim=1).squeeze(0).cpu().numpy()  # [num_classes]
        pred_id = int(prob.argmax())
        results.append({
            "text": sent,
            "pred_id": pred_id,
            "pred_label": ID2LABEL[pred_id],
            "probs": {
                "uncertain": float(prob[LABEL2ID['uncertain']]),
                "negative":  float(prob[LABEL2ID['negative']]),
                "positive":  float(prob[LABEL2ID['positive']]),
            }
        })
        probs_all.append(prob)

    para_summary = None
    if probs_all:
        mean_prob = np.stack(probs_all, axis=0).mean(axis=0)
        para_summary = {
            "paragraph_pred_id": int(mean_prob.argmax()),
            "paragraph_pred_label": ID2LABEL[int(mean_prob.argmax())],
            "paragraph_probs": {
                "uncertain": float(mean_prob[LABEL2ID['uncertain']]),
                "negative":  float(mean_prob[LABEL2ID['negative']]),
                "positive":  float(mean_prob[LABEL2ID['positive']]),
            }
        }
    return results, para_summary

# ===== 4) 테스트 실행 =====
if __name__ == "__main__":
    paragraph = """
캄보디아에서 개발하다가 왔는데 실력이 많이 좋아졌어요"""
    sents = split_sentences(paragraph)
    sent_results, para_result = predict_sentences(sents)

    print("=== Sentence-level ===")
    for r in sent_results:
        print(f"- {r['text']}")
        print(f"  -> pred: {r['pred_label']}  probs={r['probs']}")

    print("\n=== Paragraph-level (mean of probs) ===")
    print(para_result)