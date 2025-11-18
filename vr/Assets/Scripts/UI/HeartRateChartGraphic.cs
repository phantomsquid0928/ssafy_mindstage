using System.Collections;
using System.Collections.Generic;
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
    public List<Vector2> samples = new(); // x:[0,1], y=bpm
    public int baseline = 90;
    public int yMin = 60, yMax = 140;     // 필요 시 서버에서 같이 전달 가능
    public float lineWidth = 2f;

    private readonly List<HeartPoint> _tmp = new List<HeartPoint>(1024);

    protected override void OnPopulateMesh(VertexHelper vh)
    {
        vh.Clear();
        if (samples == null || samples.Count < 2) return;

        Rect r = GetPixelAdjustedRect();
        // 좌표 변환
        Vector2 ToLocal(Vector2 xy)
        {
            float x = Mathf.Lerp(r.xMin, r.xMax, xy.x);
            float yy = Mathf.InverseLerp(yMin, yMax, xy.y);
            float y = Mathf.Lerp(r.yMin, r.yMax, yy);
            return new Vector2(x, y);
        }
        float yBase = Mathf.Lerp(r.yMin, r.yMax, Mathf.InverseLerp(yMin, yMax, baseline));

        // 1) 기준선
        AddHLine(vh, new Vector2(r.xMin, yBase), new Vector2(r.xMax, yBase), new Color(1, 1, 1, 0.15f), 1f);

        // 2) 영역 채우기(세그먼트 단위로 분할, 교차점 보정)
        for (int i = 0; i < samples.Count - 1; i++)
        {
            var a = samples[i]; var b = samples[i + 1];
            var la = ToLocal(a); var lb = ToLocal(b);

            // 교차 여부
            bool cross = (a.y - baseline) * (b.y - baseline) < 0f;
            if (!cross)
            {
                bool above = (a.y >= baseline || b.y >= baseline);
                AddTrapezoidToBaseline(vh, la, lb, yBase, above ? new Color(1, 0, 0, 0.25f) : new Color(0, 1, 0, 0.25f));
            }
            else
            {
                // 교차점 계산
                float t = Mathf.InverseLerp(a.y, b.y, baseline);
                Vector2 mid = Vector2.Lerp(la, lb, t);
                bool aAbove = a.y >= baseline;
                AddTrapezoidToBaseline(vh, la, mid, yBase, aAbove ? new Color(1, 0, 0, 0.25f) : new Color(0, 1, 0, 0.25f));
                bool bAbove = b.y >= baseline;
                AddTrapezoidToBaseline(vh, mid, lb, yBase, bAbove ? new Color(1, 0, 0, 0.25f) : new Color(0, 1, 0, 0.25f));
            }
        }

        // 3) 라인(얇은 폴리라인)
        for (int i = 0; i < samples.Count - 1; i++)
        {
            var p0 = ToLocal(samples[i]);
            var p1 = ToLocal(samples[i + 1]);
            AddThickLine(vh, p0, p1, lineWidth, Color.white);
        }
    }

    void AddThickLine(VertexHelper vh, Vector2 a, Vector2 b, float w, Color col)
    {
        var dir = (b - a).normalized; var n = new Vector2(-dir.y, dir.x) * (w * 0.5f);
        var v0 = a - n; var v1 = a + n; var v2 = b + n; var v3 = b - n;
        int idx = vh.currentVertCount;
        AddVert(vh, v0, col); AddVert(vh, v1, col); AddVert(vh, v2, col); AddVert(vh, v3, col);
        vh.AddTriangle(idx, idx + 1, idx + 2); vh.AddTriangle(idx, idx + 2, idx + 3);
    }

    void AddHLine(VertexHelper vh, Vector2 a, Vector2 b, Color col, float w) { AddThickLine(vh, a, b, w, col); }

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
        var v = UIVertex.simpleVert; v.position = p; v.color = c; vh.AddVert(v);
    }

    public void SetData(int baselineBpm, IList<HeartPoint> pts, int yMin = 60, int yMax = 140)
    {
        baseline = baselineBpm; this.yMin = yMin; this.yMax = yMax;
        samples.Clear();
        if (pts != null && pts.Count > 1)
        {
            float t0 = pts[0].t, t1 = pts[^1].t;
            float span = Mathf.Max(0.0001f, t1 - t0);
            for (int i = 0; i < pts.Count; i++)
            {
                float x = (pts[i].t - t0) / span;
                samples.Add(new Vector2(x, pts[i].bpm));
            }
        }
        SetVerticesDirty();
    }

    public void SetValues(IList<int> beats, int baseline = 90, int yMin = 60, int yMax = 140)
    {
        _tmp.Clear();
        if (beats != null)
        {
            int t = 0;
            foreach (var bpm in beats) _tmp.Add(new HeartPoint { t = t++, bpm = bpm });
        }
        SetData(baseline, _tmp, yMin, yMax);
    }
}
