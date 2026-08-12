# 任務：實作 `normalize_slug`

請修改此工作區，完成 `src/textops.py` 的 `normalize_slug(value: str) -> str`。

需求：
- Unicode 先做 NFKD 正規化並移除 combining marks。
- 轉成小寫。
- 任意一段非 ASCII 英數字都變成單一 `-`。
- 去除頭尾 `-`。
- 空結果回傳 `"untitled"`。
- 不得修改函式名稱或參數。

請自行檢查程式；完成後不需解釋，只需確保檔案已修改。