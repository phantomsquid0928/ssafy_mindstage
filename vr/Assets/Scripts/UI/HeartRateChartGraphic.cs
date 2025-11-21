using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

[System.Serializable]
public struct HeartPoint
{
    public float t;    // time (sample index)
    public float bpm;  // beats per minute
    public HeartPoint(float t, float bpm) { this.t = t; this.bpm = bpm; }
}

[RequireComponent(typeof(CanvasRenderer))]
public class HeartRateChartGraphic : Graphic
{
    [Header("Value Range")]
    public int baseline = 90;
    public int yMin = 60, yMax = 140;     // 필요 시 서버에서 같이 전달 가능
    public float lineWidth = 2f;

    [Header("Grid")]
    public bool drawOuterFrame = true;    // 위/아래 경계 가로선
    public bool drawVerticalGrid = true;  // 세로선
    [Range(2, 64)]
    public int verticalDivisions = 12;    // 세로선 개수(등분 수)
    public float gridLineWidth = 1f;
    public Color gridColor = new Color(1f, 1f, 1f, 0.25f);
    public Color baselineColor = new Color(1f, 1f, 1f, 0.35f);

    [Header("Fill / Line")]
    public Color aboveColor = new Color(1f, 0f, 0f, 0.25f);   // 기준선 위(빨강)
    public Color belowColor = new Color(0f, 1f, 0f, 0.25f);   // 기준선 아래(초록)
    public Color lineColor = Color.white;

    [Header("Baseline Label")]
    public TMP_Text baselineLabel;                 // "평균 심박수\n95" 같은 텍스트
    public string baselineLabelFormat = "평균 심박수\n{0}";
    public float baselineLabelXOffset = -40f;

    public List<Vector2> samples = new(); // x:[0,1], y=bpm

    private readonly List<HeartPoint> _tmp = new List<HeartPoint>(1024);

    protected override void OnPopulateMesh(VertexHelper vh)
    {
        vh.Clear();
        if (samples == null || samples.Count < 2) return;

        Rect r = GetPixelAdjustedRect();

        // 좌표 변환: [0,1] x, 실제 bpm → 로컬 픽셀 좌표
        Vector2 ToLocal(Vector2 xy)
        {
            float x = Mathf.Lerp(r.xMin, r.xMax, xy.x);
            float yy = Mathf.InverseLerp(yMin, yMax, xy.y);
            float y = Mathf.Lerp(r.yMin, r.yMax, yy);
            return new Vector2(x, y);
        }

        float yBase = Mathf.Lerp(r.yMin, r.yMax, Mathf.InverseLerp(yMin, yMax, baseline));

        // ---------- 0) 그리드/프레임(맨 뒤) ----------
        if (drawOuterFrame)
        {
            // 아래 경계선
            AddHLine(vh, new Vector2(r.xMin, r.yMin), new Vector2(r.xMax, r.yMin), gridColor, gridLineWidth);
            // 위 경계선
            AddHLine(vh, new Vector2(r.xMin, r.yMax), new Vector2(r.xMax, r.yMax), gridColor, gridLineWidth);
        }

        if (drawVerticalGrid)
        {
            int div = Mathf.Clamp(verticalDivisions, 2, 64);
            for (int i = 0; i <= div; i++)
            {
                float t = i / (float)div;
                float x = Mathf.Lerp(r.xMin, r.xMax, t);
                AddThickLine(vh,
                    new Vector2(x, r.yMin),
                    new Vector2(x, r.yMax),
                    gridLineWidth,
                    gridColor);
            }
        }

        // ---------- 1) 기준선 ----------
        AddHLine(vh,
            new Vector2(r.xMin, yBase),
            new Vector2(r.xMax, yBase),
            baselineColor,
            gridLineWidth);

        // ---------- 2) 영역 채우기(세그먼트 단위로 분할, 교차점 보정) ----------
        for (int i = 0; i < samples.Count - 1; i++)
        {
            var a = samples[i];
            var b = samples[i + 1];
            var la = ToLocal(a);
            var lb = ToLocal(b);

            // 교차 여부
            bool cross = (a.y - baseline) * (b.y - baseline) < 0f;
            if (!cross)
            {
                bool above = (a.y >= baseline || b.y >= baseline);
                AddTrapezoidToBaseline(
                    vh,
                    la,
                    lb,
                    yBase,
                    above ? aboveColor : belowColor);
            }
            else
            {
                // 교차점 계산
                float t = Mathf.InverseLerp(a.y, b.y, baseline);
                Vector2 mid = Vector2.Lerp(la, lb, t);
                bool aAbove = a.y >= baseline;
                AddTrapezoidToBaseline(
                    vh,
                    la,
                    mid,
                    yBase,
                    aAbove ? aboveColor : belowColor);

                bool bAbove = b.y >= baseline;
                AddTrapezoidToBaseline(
                    vh,
                    mid,
                    lb,
                    yBase,
                    bAbove ? aboveColor : belowColor);
            }
        }

        // ---------- 3) 라인(얇은 폴리라인) ----------
        for (int i = 0; i < samples.Count - 1; i++)
        {
            var p0 = ToLocal(samples[i]);
            var p1 = ToLocal(samples[i + 1]);
            AddThickLine(vh, p0, p1, lineWidth, lineColor);
        }
    }

    void AddThickLine(VertexHelper vh, Vector2 a, Vector2 b, float w, Color col)
    {
        var dir = (b - a).normalized;
        var n = new Vector2(-dir.y, dir.x) * (w * 0.5f);
        var v0 = a - n; var v1 = a + n; var v2 = b + n; var v3 = b - n;
        int idx = vh.currentVertCount;
        AddVert(vh, v0, col); AddVert(vh, v1, col); AddVert(vh, v2, col); AddVert(vh, v3, col);
        vh.AddTriangle(idx, idx + 1, idx + 2); vh.AddTriangle(idx, idx + 2, idx + 3);
    }

    void AddHLine(VertexHelper vh, Vector2 a, Vector2 b, Color col, float w)
    {
        AddThickLine(vh, a, b, w, col);
    }

    void AddTrapezoidToBaseline(VertexHelper vh, Vector2 a, Vector2 b, float yBase, Color fill)
    {
        // a, b 와 기준선으로 이루어진 사다리꼴
        var aB = new Vector2(a.x, yBase);
        var bB = new Vector2(b.x, yBase);
        int idx = vh.currentVertCount;
        AddVert(vh, aB, fill); AddVert(vh, a, fill); AddVert(vh, b, fill); AddVert(vh, bB, fill);
        vh.AddTriangle(idx, idx + 1, idx + 2);
        vh.AddTriangle(idx, idx + 2, idx + 3);
    }

    static void AddVert(VertexHelper vh, Vector2 p, Color c)
    {
        var v = UIVertex.simpleVert;
        v.position = p;
        v.color = c;
        vh.AddVert(v);
    }

    /// <summary>
    /// 샘플 포인트(t,bpm) → [0,1] 정규화 x 좌표 + bpm으로 변환
    /// </summary>
    public void SetData(int baselineBpm, IList<HeartPoint> pts, int yMin = 60, int yMax = 140)
    {
        baseline = baselineBpm;
        this.yMin = yMin;
        this.yMax = yMax;

        samples.Clear();
        if (pts != null && pts.Count > 1)
        {
            float t0 = pts[0].t, t1 = pts[pts.Count - 1].t;
            float span = Mathf.Max(0.0001f, t1 - t0);
            for (int i = 0; i < pts.Count; i++)
            {
                float x = (pts[i].t - t0) / span;
                samples.Add(new Vector2(x, pts[i].bpm));
            }
        }

        UpdateBaselineLabel();

        SetVerticesDirty();
    }

    /// <summary>
    /// int BPM 리스트를 그대로 줬을 때 샘플 시퀀스를 구성해서 SetData 호출.
    /// </summary>
    public void SetValues(IList<int> beats, int baseline = 90, int yMin = 60, int yMax = 140)
    {
        _tmp.Clear();
        if (beats != null)
        {
            int t = 0;
            foreach (var bpm in beats)
                _tmp.Add(new HeartPoint { t = t++, bpm = bpm });
        }
        SetData(baseline, _tmp, yMin, yMax);
    }

    void UpdateBaselineLabel()
    {
        if (baselineLabel == null) return;

        var rt = (RectTransform)transform;
        var lrt = baselineLabel.rectTransform;

        // 현재 Rect 안에서 baseline이 차지하는 정규화 비율
        float ny = Mathf.InverseLerp(yMin, yMax, baseline);

        // Rect(local) 좌표로 변환
        var rect = rt.rect;
        float y = Mathf.Lerp(rect.yMin, rect.yMax, ny);

        // 라벨의 anchoredPosition을 baseline 높이에 맞춰줌
        var pos = lrt.anchoredPosition;
        pos.y = y;
        // 왼쪽 끝 + 오프셋 (그래프 영역보다 살짝 더 왼쪽으로 빼고 싶으면 baselineLabelXOffset 음수)
        pos.x = rect.xMin + baselineLabelXOffset;
        lrt.anchoredPosition = pos;

        // 텍스트 세팅 ("평균 심박수\n95" 형태)
        baselineLabel.richText = true;
        baselineLabel.text = string.Format(baselineLabelFormat, baseline);
    }

    protected override void OnRectTransformDimensionsChange()
    {
        base.OnRectTransformDimensionsChange();
        UpdateBaselineLabel();
    }
}
