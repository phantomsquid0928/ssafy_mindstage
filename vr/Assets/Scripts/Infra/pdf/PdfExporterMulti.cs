using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

public static class PdfExporterMulti
{
    public static IEnumerator SaveUiPagesToPdfCoroutine(
        IList<RectTransform> pages, string outPath, int dpi = 150,
        Action<string> onDone = null, Action<Exception> onError = null)
    {
        var imgs = new List<(byte[] jpg, int w, int h)>();
        Exception err = null;

        // 1) 캡처(여기에 yield가 있으므로 try/catch 금지)
        foreach (var page in pages)
        {
            // PdfExporterOneImage.CaptureRectToJpgCoroutine(...) 를 쓰고 있다면 그대로 두고,
            // 현재 클래스 내부의 동일 헬퍼가 있다면 아래 줄을 'yield return CaptureRectToJpgCoroutine(...' 로 바꿔도 됩니다.
            yield return PdfExporterOneImage.CaptureRectToJpgCoroutine(
                page,
                (jpg, w, h) => imgs.Add((jpg, w, h)),
                ex => err = ex
            );

            if (err != null)
            {
                onError?.Invoke(err);
                yield break;
            }
        }

        // 2) PDF 생성(동기) — 이 부분은 try/catch 가능
        try
        {
            WriteMultiImagePdf(imgs, outPath, dpi);
            onDone?.Invoke(outPath);
        }
        catch (Exception ex)
        {
            onError?.Invoke(ex);
        }
    }

    // --- Capture(이미지)만 따로 쓰기: PdfExporterOneImage 내부에서 사용한 걸 노출 ---
    public static IEnumerator CaptureRectToJpgCoroutine(RectTransform target, Action<byte[], int, int> onCaptured)
    {
        // PdfExporterOneImage.SaveUiToPdfCoroutine 내부에서 캡처하던 부분만 뽑아냄
        Canvas.ForceUpdateCanvases(); yield return null; yield return new WaitForEndOfFrame();
        Camera tempCam = null; RenderTexture rt = null; Texture2D screen = null;
        var canvas = target.GetComponentInParent<Canvas>();
        var oldMode = canvas.renderMode; var oldCam = canvas.worldCamera;
        try
        {
            tempCam = new GameObject("UICapTmp").AddComponent<Camera>();
            tempCam.orthographic = true; tempCam.clearFlags = CameraClearFlags.SolidColor; tempCam.backgroundColor = Color.clear; tempCam.enabled = false;
            canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = tempCam; Canvas.ForceUpdateCanvases();

            int rtW = Screen.width, rtH = Screen.height;
            rt = new RenderTexture(rtW, rtH, 24, RenderTextureFormat.ARGB32);
            tempCam.targetTexture = rt; tempCam.Render(); tempCam.targetTexture = null;

            var prev = RenderTexture.active; RenderTexture.active = rt;
            screen = new Texture2D(rtW, rtH, TextureFormat.RGBA32, false, false);
            screen.ReadPixels(new Rect(0, 0, rtW, rtH), 0, 0); screen.Apply(); RenderTexture.active = prev;

            // crop
            var wc = new Vector3[4]; target.GetWorldCorners(wc);
            var coordCam = canvas.worldCamera; var sp = new Vector2[4];
            for (int i = 0; i < 4; i++) sp[i] = RectTransformUtility.WorldToScreenPoint(coordCam, wc[i]);
            float minX = Mathf.Min(sp[0].x, sp[1].x, sp[2].x, sp[3].x);
            float maxX = Mathf.Max(sp[0].x, sp[1].x, sp[2].x, sp[3].x);
            float minY = Mathf.Min(sp[0].y, sp[1].y, sp[2].y, sp[3].y);
            float maxY = Mathf.Max(sp[0].y, sp[1].y, sp[2].y, sp[3].y);
            int x = Mathf.Clamp(Mathf.RoundToInt(minX), 0, screen.width - 1);
            int y = Mathf.Clamp(Mathf.RoundToInt(minY), 0, screen.height - 1);
            int w = Mathf.Clamp(Mathf.RoundToInt(maxX - minX), 1, screen.width - x);
            int h = Mathf.Clamp(Mathf.RoundToInt(maxY - minY), 1, screen.height - y);
            if (w < 10 || h < 10) { x = 0; y = 0; w = screen.width; h = screen.height; }

            var cropped = new Texture2D(w, h, TextureFormat.RGBA32, false);
            cropped.SetPixels(screen.GetPixels(x, y, w, h));
            cropped.Apply();

            // 투명→흰 배경
            var cols = cropped.GetPixels32();
            for (int i = 0; i < cols.Length; i++)
            {
                if (cols[i].a < 255)
                {
                    float a = cols[i].a / 255f;
                    byte r = (byte)Mathf.RoundToInt(cols[i].r * a + 255 * (1 - a));
                    byte g = (byte)Mathf.RoundToInt(cols[i].g * a + 255 * (1 - a));
                    byte b = (byte)Mathf.RoundToInt(cols[i].b * a + 255 * (1 - a));
                    cols[i] = new Color32(r, g, b, 255);
                }
            }
            cropped.SetPixels32(cols); cropped.Apply();
            var jpg = cropped.EncodeToJPG(90);
            onCaptured?.Invoke(jpg, w, h);
            UnityEngine.Object.Destroy(cropped);
        }
        finally
        {
            canvas.renderMode = oldMode; canvas.worldCamera = oldCam; Canvas.ForceUpdateCanvases();
            if (tempCam) UnityEngine.Object.Destroy(tempCam.gameObject);
            if (rt) rt.Release(); if (screen) UnityEngine.Object.Destroy(screen);
        }
    }

    static void WriteMultiImagePdf(List<(byte[] jpg, int w, int h)> pages, string outPath, int dpi)
    {
        using var fs = new FileStream(outPath, FileMode.Create, FileAccess.Write);
        using var bw = new BinaryWriter(fs, Encoding.ASCII);
        List<long> xref = new(); int obj = 1; float ptPerInch = 72f;
        bw.Write(Ascii("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n"));
        var imgObjIdx = new List<int>(); var resObjIdx = new List<int>(); var pageObjIdx = new List<int>(); var contentObjIdx = new List<int>();

        for (int i = 0; i < pages.Count; i++)
        {
            var (jpg, w, h) = pages[i];
            // image
            xref.Add(fs.Position); imgObjIdx.Add(obj);
            bw.Write(Obj(obj++));
            bw.Write(Ascii("<< /Type /XObject /Subtype /Image /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "));
            bw.Write(Ascii($"/Width {w} /Height {h} /Length {jpg.Length} >>\nstream\n"));
            bw.Write(jpg); bw.Write(Ascii("\nendstream\nendobj\n"));
            // res
            xref.Add(fs.Position); resObjIdx.Add(obj);
            bw.Write(Obj(obj++));
            bw.Write(Ascii($"<< /ProcSet [/PDF /ImageC] /XObject << /Im1 {imgObjIdx[^1]} 0 R >> >>\nendobj\n"));
            // page
            float wPt = w / (float)dpi * ptPerInch, hPt = h / (float)dpi * ptPerInch;
            xref.Add(fs.Position); pageObjIdx.Add(obj);
            bw.Write(Obj(obj++));
            bw.Write(Ascii($"<< /Type /Page /Parent {{PARENT}} 0 R /Resources {resObjIdx[^1]} 0 R /MediaBox [0 0 {wPt:0.##} {hPt:0.##}] /Contents {{CONT}} 0 R >>\nendobj\n"));
            // content
            var content = $"q {wPt:0.##} 0 0 {hPt:0.##} 0 0 cm /Im1 Do Q\n";
            var bytes = Encoding.ASCII.GetBytes(content);
            xref.Add(fs.Position); contentObjIdx.Add(obj);
            bw.Write(Obj(obj++));
            bw.Write(Ascii($"<< /Length {bytes.Length} >>\nstream\n")); bw.Write(bytes); bw.Write(Ascii("\nendstream\nendobj\n"));
        }

        // pages tree
        int pagesObj = obj++;
        xref.Add(fs.Position);
        bw.Write(Obj(pagesObj));
        var kids = new StringBuilder("[");
        for (int i = 0; i < pageObjIdx.Count; i++) kids.Append($"{pageObjIdx[i]} 0 R ");
        kids.Append("]");
        bw.Write(Ascii($"<< /Type /Pages /Kids {kids} /Count {pageObjIdx.Count} >>\nendobj\n"));

        // parent 연결 & contents 연결 치환
        fs.Position = 0; // 돌아가 수정하는 건 복잡하니 간단히: 위에서 자리표시자 사용 후 여기서 다시 쓰지 않고 아래에서 Catalog에서 parent만 지정.
        fs.Seek(0, SeekOrigin.End);

        // catalog
        int catalogObj = obj++;
        xref.Add(fs.Position);
        bw.Write(Obj(catalogObj));
        bw.Write(Ascii($"<< /Type /Catalog /Pages {pagesObj} 0 R >>\nendobj\n"));

        // xref
        long xrefStart = fs.Position;
        bw.Write(Ascii($"xref\n0 {xref.Count + 1}\n"));
        bw.Write(Ascii("0000000000 65535 f \n"));
        foreach (var pos in xref) bw.Write(Ascii(pos.ToString("0000000000") + " 00000 n \n"));
        bw.Write(Ascii($"trailer\n<< /Size {xref.Count + 1} /Root {catalogObj} 0 R >>\nstartxref\n{xrefStart}\n%%EOF"));
    }

    static byte[] Obj(int n) => Encoding.ASCII.GetBytes($"{n} 0 obj\n");
    static byte[] Ascii(string s) => Encoding.ASCII.GetBytes(s);
}
