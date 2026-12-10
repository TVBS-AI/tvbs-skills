# RoomCord 版的 trends-query

這個資料夾產生 RoomCord skill market 上的 `trends-query`：同仁在自己的 Assistant 或 room 的 agent 上安裝，第一次使用時用公司帳號按一次「允許」，之後的對話直接用，90 天後 key 到期再配對一次。做法照 News Radar 的 `newsradar-query`。

Claude Code 版（`plugins/tvbs-trends/skills/trends-query/`）是 API 說明的唯一來源：哪個問題用哪個指令、參數、回應信封、常見情境，都從那裡原樣帶入。RoomCord 版只另外寫 RoomCord 不一樣的地方：

- 一律連同一個伺服器，CLI 的版本固定，不用 `@latest`。
- 擁有者在 managed egress 設了 key 的 agent，用 `scripts/trends.sh` 送請求，不配對。
- 其他 agent 用 CLI 配對一次，key 存在那個 agent 的家目錄。

## 這裡有什麼

| 路徑 | 用途 |
|---|---|
| `SKILL.template.md` | RoomCord 版的原稿。`<!-- include: <標題> -->` 帶入 Claude Code 版那一節；`<!-- build: market -->`／`<!-- build: test -->` 的區塊只出現在那一版；`{{base}}`、`{{cli <參數>}}` 換成那一版的伺服器與 CLI 指令 |
| `SKILL.md` | market 版，由 `pack_skill.py` 產生並 commit。不要手改 |
| `skill.json` | market 的 id、版本、名稱、trustLevel |
| `pack_skill.py` | 產生 `SKILL.md`，打包兩個版本。CLI 的版本固定在這裡（`CLI_VERSION`） |
| `scripts/trends.sh` | 用 egress 的 key 送一個請求。key 從 `TVBS_TRENDS_API_KEY` 讀，經 stdin 交給 curl；只送往 `trends.tvbs.ai` 與 `trends.tvbs.dev`，只打 CLI 的九個指令對應的端點 |
| `scripts/test-cli.sh` | 只在測試版：下載還沒上 npm 的 CLI 套件，核對 SHA-256，從 `/` 以 npx 執行，並連測試環境 |
| `test_pack_skill.py`、`test_scripts.py` | 測試 |

放在 repo 根目錄的 `roomcord/`，不在 plugin 裡：Claude Code 的 plugin 不會帶著它發出去，裝了 plugin 的人也不會看到兩個 `trends-query`。改了 Claude Code 版之後，要在這裡重新產生 `SKILL.md`；測試會比對兩邊，`SKILL.md` 過期時打包會拒絕。

## 兩個版本

| | market 版 | 測試版 |
|---|---|---|
| id | `trends-query` | `trends-query-test` |
| 伺服器 | `https://trends.tvbs.ai` | `https://trends.tvbs.dev`（登入用 staging 的 Clerk） |
| CLI | `npx -y @tvbs-ai/tvbs-trends@0.4.0`，從 npm | `scripts/test-cli.sh`：從指定的網址下載套件，SHA-256 不符就不執行 |
| 裝在哪裡 | skill market | 擁有者 Assistant 的私有 skill |

測試版用來在 CLI 0.4.0 上 npm 之前，先在 RoomCord 走一次配對與查詢。它不會測到 npx 從 npm 安裝的那一段；那一段 News Radar 已經在 RoomCord 跑過。

## 產生與打包

在 repo 的根目錄執行。

```bash
python3 -m unittest discover -s roomcord/tvbs-trends -v
```

改了 `SKILL.template.md` 或 Claude Code 版的 `SKILL.md` 之後，重新產生並 commit `SKILL.md`：

```bash
python3 roomcord/tvbs-trends/pack_skill.py
```

market 版。從要上架的那個 commit 的乾淨 checkout 打包：

```bash
python3 roomcord/tvbs-trends/pack_skill.py --pack <資料夾>
```

測試版。測試版的 `scripts/test-cli.sh` 寫著 CLI 套件的網址，所以要照這個順序做：

1. 在 `TVBS-AI/tvbs-trends-alert` 要測的那個 commit 的 `clients/npm/` 執行 `npm pack`。之後都用這個檔案本身，不要重新打包：重新打包的 SHA-256 不一定一樣。
2. 在這個 repo 開一個暫時的分支，把 CLI 套件 commit 成 `roomcord-test/tvbs-ai-tvbs-trends-0.4.0.tgz`，push 這個分支。
3. 取這個 commit 的 raw 網址：`https://raw.githubusercontent.com/TVBS-AI/tvbs-skills/<commit>/roomcord-test/tvbs-ai-tvbs-trends-0.4.0.tgz`。網址裡用 commit，不用分支的名稱，這樣網址上的檔案不會變。
4. 用這個網址打包測試版：

   ```bash
   python3 roomcord/tvbs-trends/pack_skill.py --pack <資料夾> --test --cli-tarball <CLI 套件.tgz> --cli-url <第 3 步的網址>
   ```

5. 把測試版的套件 commit 到同一個分支，成為第二個 commit。它不能和 CLI 套件放在同一個 commit：它的內容含有 CLI 套件那個 commit 的 hash。

`pack_skill.py` 確認 CLI 套件是 `@tvbs-ai/tvbs-trends@0.4.0`，算出 SHA-256，和網址一起填進測試版的 `scripts/test-cli.sh`。兩個打包的指令都印出寫出的 `<id>-<版本>.tgz` 與它的 SHA-256。

## 上架的流程

- **每一次上架到 market 都要擁有者在決策檔核准**，把測試版裝成私有 skill 也一樣。決策檔附上套件的網址與 SHA-256；核准之前不發布。
- **由擁有者的 Assistant 發布（agent-first）**。market 的 id 屬於發布它的 Assistant。用對話請 Assistant 做，不要繞過 Assistant 自己發布。
- **檔案以網址加 SHA-256 交給 Assistant**，不要把內容貼進訊息。在這個 repo 開一個暫時的分支，把套件 commit 成 `roomcord-test/<套件>.tgz`，給那個 commit 的 raw 網址。測試版照〈產生與打包〉的順序，和它的 CLI 套件放在同一個分支。發布後就可以刪掉 market 版的分支；測試版的分支要留到私下測試結束，因為每個裝了測試版的 agent 第一次執行時，才從這個分支下載 CLI。
- **Assistant 照它自己的上架流程做**：先放成草稿、跑檢查，給擁有者看，等擁有者在下一則訊息明確核准才發布。第一次是建立新的 skill，之後是發布新版本。
- **上架前的 key 檢查**：Assistant 上架前會找 key。一行裡只要有 `名稱=值` 或 `名稱: 值`（變數、YAML 的鍵、說明文字和註解都算），名稱含 secret、token、password、passwd 或 api key（`apikey`、`api_key`、`api-key`），值又像一把 key，它就擋下，要擁有者核准才能繼續。第一次上架時，`scripts/trends.sh` 裡放正規表示式的 `TOKEN_SHAPE` 就因此被擋，所以改名成 `TTK_SHAPE`。放樣式或範例值的名稱，不要用這些字。
- **版本發布後不能改**：每次上架都要升 `skill.json` 的版本。
- **已安裝的 agent 不會自動更新**：發新版後，請每個裝了的 agent 自己更新。
- **先私下測，再上架**：測試版裝成 Assistant 的私有 skill，在新的對話以同事的一句話發問，走完配對；再開一個新的對話，確認沿用同一把 key。agent 的回覆不能當證據，要看伺服器的紀錄：配對的名稱、來源網路，以及之後的請求用的是哪一把 key。

## managed egress

主要的路是配對：沒有 egress key 的 agent 第一次使用時配對一次。managed egress 是擁有者可以另外選的路：擁有者在 RoomCord 替一個 agent 設一把 Trends 的 key（team key 或個人 key），這把 key 給它回答的每個人共用。設了之後，skill 的檢查印出 `key=set`，agent 改用 `scripts/trends.sh`，不配對。credential 由擁有者自己設，這個 repo 不提供設定的工具。

credential 這樣設：

- 環境變數 `TVBS_TRENDS_API_KEY`，`provider` 必填。
- 主機只填這一版連的主機：market 版 `trends.tvbs.ai`，測試版 `trends.tvbs.dev`。填了別的主機，替身值不會被換成 key，伺服器回 401。
- `authentication: bearer`。

News Radar 在 RoomCord 量過這幾件事（2026-12-02 起，在 News Radar 自己的主機上）：

- **替身值**：agent 的環境變數裡是替身值，開頭與長度和真的 key 一樣，SHA-256 不同。從格式分不出替身值與 key，所以 skill 只看這個變數有沒有設（`key=set`），`scripts/trends.sh` 也不檢查 key 的形狀，只擋會弄壞 curl 設定的字元：引號、反斜線、空白與控制字元。
- **header**：量過的只有 `Authorization: Bearer <替身值>` 配上 `authentication: bearer`：伺服器的紀錄是真的 key；不帶 header、帶自己編的同形狀 key、key 撤銷之後，都是 401。`X-API-Key` 沒有量過。Trends 的伺服器收 Bearer，所以 `scripts/trends.sh` 只送 `Authorization: Bearer`，和量過的做法一樣。
- **TLS**：RoomCord 透明攔截 agent 的連線，沒有 `*_PROXY` 這類變數。對設了 egress key 的主機，proxy 用 RoomCord 自己的憑證機構重新簽發憑證。系統的憑證庫、`CURL_CA_BUNDLE` 與 `SSL_CERT_FILE` 都信任這個 CA，所以 curl 連得上；`scripts/trends.sh` 以 `env -i` 執行 curl，只靠系統的憑證庫，News Radar 量過這樣也連得上。CLI 只信任 Node 內建的憑證機構，所以連不上：這就是 `key=set` 一律用 `scripts/trends.sh`、不執行 CLI 的原因。沒有設 egress key 的主機，憑證是主機自己的，所以 `key=unset` 的 agent 可以用 CLI。

## 還沒量過的事

- Trends 自己的 egress 這條路沒有在 RoomCord 從頭到尾跑過：上面幾件事是 News Radar 在它的主機上量的。私下測試時要確認伺服器的紀錄是 egress 那把 key。
- 所有 RoomCord 的 agent 共用一個對外 IP，所以全公司在 RoomCord 的配對共用伺服器每個網路的上限：一分鐘內開始 5 次，同時 10 個還沒完成。skill 遇到 429 會請人等幾分鐘，不會自己重試。
