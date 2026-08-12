# 任務：實作重試策略

請修改 `src/retry.py` 的 `retry_delays(attempts, base=1.0, cap=30.0)`：
- 回傳 list，長度為 attempts。
- 第 n 次等待為 `min(cap, base * 2**n)`，n 從 0 開始。
- attempts <= 0 時回傳空 list。
- base 或 cap 小於 0 時拋出 ValueError。
- 不得休眠、不得使用隨機數、不得修改函式介面。