# 任務：修正巢狀設定讀取

請修改 `src/config.py` 的 `get_path(data, path, default=None)`：
- `path` 以點號分隔，例如 `database.pool.size`。
- 支援 dict key 與 list 的十進位索引。
- 缺少 key、索引越界、型別不合或空 path 時回傳 default。
- 資料中存在的 `None` 必須回傳 `None`，不能改成 default。
- 不得修改函式介面。