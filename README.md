# 笨鳥先飛 benbird

桌面角落的一隻大笨鳥。頭會跟著游標轉，NTU COOL 有作業快到期時走出來提醒你；剩不到三小時，換傅鐘出來敲。

目前進度：桌寵可以跑了，用的是暫時的向量圖；正式美術、音效、安靜時段還沒做。

- [同類產品調查](docs/research.md)：看了哪些桌寵、它們的共同點
- [初步架構](docs/architecture.md)：三層設計、資料來源、技術選型、里程碑
- [Claude Duet 每日任務提示詞](scheduled/duet-daily.md)：主要的資料來源
- [Claude 桌面版排程提示詞](scheduled/ntu-cool-daily.md)：備用

## 啟動桌寵

```powershell
uv run --extra pet python -m benbird
```

鳥會站在螢幕右下角，頭跟著游標轉，游標一分鐘沒動就睡著。點牠會報最近一份作業，拖曳可以換位置，右鍵或系統匣圖示可以更新、暫停提醒、離開。每小時自動抓一次行事曆；作業進到 3 天內、24 小時內、3 小時內各提醒一次，最後一級換傅鐘出來敲。

## 抓作業

```powershell
uv run python -m benbird.fetch
```

第一次執行會建立 `~/.benbird/config.toml`，把行事曆的私人 iCal 網址貼進去再跑一次。結果寫到 `~/.benbird/inbox.json`，並印出每份作業剩多久。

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
  config.py      讀 ~/.benbird/config.toml
  fetch.py       更新 inbox.json 的指令
  fetchers/      資料來源：ics.py 讀 iCal 網址（Canvas API 待做）
  pet/           桌寵：window.py 視窗、art.py 繪圖、bubble.py 泡泡、app.py 串接、logic.py 判斷
scheduled/       給 Claude 排程任務用的提示詞
assets/sprites/  角色圖（待做）
```

非官方專案，與國立臺灣大學及 NTU COOL 團隊無關。
