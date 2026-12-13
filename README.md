# 笨鳥先飛 benbird

桌面角落的一隻大笨鳥。頭會跟著游標轉，NTU COOL 有作業快到期時走出來提醒你；剩不到三小時，換傅鐘出來敲。

目前是規劃階段：資料格式、提醒規則和測試已經有了，桌寵視窗還沒做。

- [同類產品調查](docs/research.md)：看了哪些桌寵、它們的共同點
- [初步架構](docs/architecture.md)：三層設計、資料來源、技術選型、里程碑
- [Claude Duet 每日任務提示詞](scheduled/duet-daily.md)：主要的資料來源
- [Claude 桌面版排程提示詞](scheduled/ntu-cool-daily.md)：備用

## 開發

```powershell
uv run python -m pytest
```

## 結構

```
src/benbird/
  models.py      inbox.json 的資料格式
  store.py       讀寫 inbox.json
  reminder.py    提醒規則（距離截止多久、該多大聲）
  fetchers/      資料來源介面（ICS、Canvas API 待做）
  pet/           桌寵視窗（待做）
scheduled/       給 Claude 排程任務用的提示詞
assets/sprites/  角色圖（待做）
```

非官方專案，與國立臺灣大學及 NTU COOL 團隊無關。
