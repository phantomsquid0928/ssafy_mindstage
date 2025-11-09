using System.Collections;
using UnityEngine;

public class EyeBlink : MonoBehaviour
{
    public FaceBlendshapeRegistry registry;
    public Vector2 intervalSeconds = new Vector2(2.8f, 5.0f);
    public float blinkDuration = 0.08f;
    public float blinkHold = 0.02f;
    public float blinkAmount = 100f;

    void Reset() { registry = GetComponent<FaceBlendshapeRegistry>(); }

    void Start()
    {
        if (registry == null) registry = GetComponent<FaceBlendshapeRegistry>();
        StartCoroutine(BlinkLoop());
    }

    IEnumerator BlinkLoop()
    {
        var wait = new WaitForSeconds(Random.Range(intervalSeconds.x, intervalSeconds.y));
        while (true)
        {
            // ´ÝÈû
            yield return registry.LerpToPose(new System.Collections.Generic.Dictionary<string, float>
            {
                ["eyeBlink_L"] = blinkAmount,
                ["eyeBlink_R"] = blinkAmount
            }, blinkDuration);

            yield return new WaitForSeconds(blinkHold);

            // ¿­¸²
            yield return registry.LerpToPose(new System.Collections.Generic.Dictionary<string, float>
            {
                ["eyeBlink_L"] = 0f,
                ["eyeBlink_R"] = 0f
            }, blinkDuration);

            wait = new WaitForSeconds(Random.Range(intervalSeconds.x, intervalSeconds.y));
            yield return wait;
        }
    }
}
