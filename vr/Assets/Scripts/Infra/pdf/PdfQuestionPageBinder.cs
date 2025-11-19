using App.Services;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;

public class PdfQuestionPageBinder : MonoBehaviour
{
    public TMP_Text tTitle;
    public TMP_Text tAvg;
    public Transform contentRoot;  // Table/Viewport/Content
    public GameObject qnaItemPrefab;

    // labels 는 ReportDetailDto.qnaList[i].labels 그대로 넘겨받을 수 있게 인자 추가 가능
    public void Bind(
        int questionIndex,
        QnaItemDto main,
        IList<QnaItemDto> followUps)
    {
        if (!contentRoot || !qnaItemPrefab || main == null) return;

        // 제목
        if (tTitle)
        {
            // 메인 질문 텍스트가 null 일 수도 있어서 방어
            var q = main.question ?? main.relatedQuestion ?? "";
            tTitle.SetText($"질문 {questionIndex}");
        }

        // 평균 심박수: 아직 API 없으니 "- bpm" + 흐린 색으로 비활성화 느낌
        if (tAvg)
        {
            tAvg.text = "평균 심박수 : - bpm";
            var c = tAvg.color;
            tAvg.color = new Color(c.r, c.g, c.b, 0.5f); // 반투명
        }

        // 기존 내용 제거
        for (int i = contentRoot.childCount - 1; i >= 0; i--)
            Object.Destroy(contentRoot.GetChild(i).gameObject);

        // 1) 메인 QnA
        AddQnA(main.question, main.answer);

        // 2) 꼬리질문들
        if (followUps != null)
        {
            foreach (var fu in followUps)
            {
                if (fu == null) continue;
                AddQnA(fu.relatedQuestion, fu.answer);
            }
        }
    }

    void AddQnA(string questionText, string answerText)
    {
        var item = Object.Instantiate(qnaItemPrefab, contentRoot).transform;

        var qNode = item.Find("Question");
        if (qNode)
        {
            var qText = qNode.GetComponentInChildren<TMP_Text>(true);
            if (qText) qText.SetText(questionText ?? "");
        }

        var aNode = item.Find("Answer");
        if (aNode)
        {
            var aText = aNode.GetComponentInChildren<TMP_Text>(true);
            if (aText) aText.SetText(answerText ?? "");
        }
    }
}
