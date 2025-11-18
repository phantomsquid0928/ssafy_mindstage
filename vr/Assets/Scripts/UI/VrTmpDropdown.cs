using TMPro;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.XR.Interaction.Toolkit.UI; // XR 쓰면 사용

public class VrTmpDropdown : TMP_Dropdown
{
    [Header("VR용 드롭다운 정렬 설정")]
    [SerializeField] private bool dropdownOverrideSorting = false;
    [SerializeField] private int dropdownSortingOrder = 0;

    protected override GameObject CreateDropdownList(GameObject template)
    {
        // 원래 TMP_Dropdown이 하던 동작 먼저 수행
        var go = base.CreateDropdownList(template);
        Debug.Log(go.name);

        // 1) Canvas 정렬 값 다시 세팅
        var canvas = go.GetComponent<Canvas>();
        if (canvas != null)
        {
            canvas.overrideSorting = dropdownOverrideSorting;
            canvas.sortingOrder = dropdownSortingOrder;
        }

        return go;
    }
}
