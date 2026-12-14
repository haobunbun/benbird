# 笨鳥先飛 benbird

桌面角落的一隻大笨鳥。頭會跟著游標轉，NTU COOL 有作業快到期時走出來提醒你；剩不到三小時，換傅鐘出來敲。

目前進度：桌寵可以跑了，有三個成長階段和聲音；造型是暫時的向量圖、聲音是合成的佔位音，安靜時段還沒做。

- [安裝與使用](docs/install.md)：給想直接用的人，從下載到接上作業
- [同類產品調查](docs/research.md)：看了哪些桌寵、它們的共同點
- [初步架構](docs/architecture.md)：三層設計、資料來源、技術選型、里程碑
- [Claude Duet 每日任務提示詞](scheduled/duet-daily.md)：主要的資料來源
- [Claude 桌面版排程提示詞](scheduled/ntu-cool-daily.md)：備用

## 啟動桌寵

雙擊 `start.bat`，或在終端機執行：

```powershell
uv run --extra pet python -m benbird
```

鳥會站在螢幕右下角，頭跟著游標轉，游標一分鐘沒動就睡著。點牠會報最近一份作業，並輪流換動作（飛上椰子樹、繞樹一圈、樹下休息、回原位），拖曳可以換位置，右鍵或系統匣圖示可以更新、暫停提醒、離開。每小時自動抓一次行事曆；作業進到 3 天內、24 小時內、3 小時內各提醒一次，最後一級傅鐘會出現在旁邊，鳥用嘴敲三下。右鍵選單的「計時器」可以設幾分鐘後敲鐘。

## 椰子樹待辦

鳥旁邊有一棵椰子樹，樹幹每一節是一件還沒做的事（作業或你自己日曆上的事），最急的在最下面。點一節看內容，按「我交了」那節就消失，樹越來越矮。

## 資料來源

設定檔 `~/.benbird/config.toml` 有三項：`ntu_cool_url`（NTU COOL 的行事曆摘要，免費）、`agent_calendar_url`（Claude Duet 或 Meta Muse 維護的 Google 日曆）、`extra_calendar_urls`（自己的待辦日曆）。有填 `agent_calendar_url` 時作業改由它提供並略過 NTU COOL，避免重複；自己的日曆一律加入。

## 成長階段

第一次啟動那天算第 1 天，每 30 天長大一階段：雛鳥 → 亞成鳥 → 成鳥。右鍵選單最上面會顯示現在是哪一階段、第幾天。想先預覽其他階段，把 `~/.benbird/config.toml` 的 `stage` 改成 `chick`、`juvenile` 或 `adult`，改回 `auto` 就照天數走。

## 聲音

提醒和點擊時會叫，三個階段叫聲不同，剩三小時那一級是鐘聲。預設只在輸出裝置是耳機時出聲，右鍵選單的「聲音」可以改成一律播放或靜音。現在的聲音是程式合成的佔位音；把自己的 `chick.wav`、`juvenile.wav`、`adult.wav`、`bell.wav` 放到 `~/.benbird/sounds/` 就會取代。鐘聲也可以從右鍵選單的「聲音 → 選擇鐘聲檔案…」換成任何 mp3 或 wav，最多播 30 秒。

## 改造型

造型都在 `src/benbird/pet/art.py`：`LOOKS` 是三個階段各自的大小、頭身比、配色和特徵（頭冠、胸前條紋、白斑、絨毛），`paint_bird` 是畫法。只想換顏色或比例改 `LOOKS` 就好。

## 抓作業

```powershell
uv run python -m benbird.fetch
```

第一次執行會建立 `~/.benbird/config.toml`，照裡面的說明貼上網址再跑一次。結果寫到 `~/.benbird/inbox.json`，並印出每份作業剩多久。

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
  pet/           桌寵：window.py 視窗、art.py 繪圖、bubble.py 泡泡、app.py 串接、logic.py 判斷、
                 growth.py 成長階段、audio.py 耳機偵測與播放、synth.py 合成聲音、state.py 記憶
scheduled/       給 Claude 排程任務用的提示詞
assets/sprites/  角色圖（待做）
```

非官方專案，與國立臺灣大學及 NTU COOL 團隊無關。
