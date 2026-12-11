# RoomCord 版的 trends-query

這個資料夾產生 RoomCord skill market 上的 `trends-query`：同仁在自己的 Assistant 或 room 的 agent 上安裝。RoomCord 已經替那個 agent 準備好身分或 key 時，同仁問了就得到答案，不用配對，也不用做任何設定。都沒有時，第一次使用時用公司帳號按一次「允許」，之後的對話直接用，90 天後 key 到期再配對一次。配對的做法照 News Radar 的 `newsradar-query`。

Claude Code 版（`plugins/tvbs-trends/skills/trends-query/`）是 API 說明的唯一來源：哪個問題用哪個指令、參數、回應信封、常見情境，都從那裡原樣帶入。RoomCord 版只另外寫 RoomCord 不一樣的地方：

- 一律連同一個伺服器，CLI 的版本固定，不用 `@latest`。
- 不先檢查環境：agent 直接執行查詢的指令，用哪一種憑證由 CLI 決定（見〈CLI 用哪一種憑證〉）。
- 只有 CLI 說沒有可以用的憑證時才配對，key 存在那個 agent 的家目錄。
- 每一種失敗要怎麼做，都寫在 skill 的〈失敗時怎麼做〉這一節，依 CLI 印出的固定文字分辨。RoomCord 新的 flavor 的指示只說「失敗時照 skill 的步驟做」，所以這一節的標題不能改。

## 這裡有什麼

| 路徑 | 用途 |
|---|---|
| `SKILL.template.md` | RoomCord 版的原稿。`<!-- include: <標題> -->` 帶入 Claude Code 版那一節；`<!-- build: market -->`／`<!-- build: test -->` 的區塊只出現在那一版；`{{base}}`、`{{cli <參數>}}` 換成那一版的伺服器與 CLI 指令 |
| `SKILL.md` | market 版，由 `pack_skill.py` 產生並 commit。不要手改 |
| `skill.json` | market 的 id、版本、名稱、trustLevel |
| `pack_skill.py` | 產生 `SKILL.md`，打包兩個版本。CLI 的版本固定在這裡（`CLI_VERSION`） |
| `scripts/test-cli.sh` | 只在測試版：下載還沒上 npm 的 CLI 套件，核對 SHA-256，從 `/` 以 npx 執行，並連測試環境 |
| `test_pack_skill.py`、`test_scripts.py` | 測試 |

放在 repo 根目錄的 `roomcord/`，不在 plugin 裡：Claude Code 的 plugin 不會帶著它發出去，裝了 plugin 的人也不會看到兩個 `trends-query`。改了 Claude Code 版之後，要在這裡重新產生 `SKILL.md`；測試會比對兩邊，`SKILL.md` 過期時打包會拒絕。

## 兩個版本

| | market 版 | 測試版 |
|---|---|---|
| id | `trends-query` | `trends-query-test` |
| 伺服器 | `https://trends.tvbs.ai` | `https://trends.tvbs.dev`（登入用 staging 的 Clerk） |
| CLI | `npx -y @tvbs-ai/tvbs-trends@0.6.1`，從 npm | `scripts/test-cli.sh`：從指定的網址下載套件，SHA-256 不符就不執行 |
| 套件裡的檔案 | `SKILL.md`、`skill.yaml` | 再加上 `scripts/test-cli.sh` |
| 裝在哪裡 | skill market | 擁有者 Assistant 的私有 skill |

- **market 版要等固定的那一版 CLI 上了 npm 才能上架。** 0.3.1 執行的是 `@tvbs-ai/tvbs-trends@0.6.1`；npm 上還沒有這一版時，每個請求都會因為 npx 裝不到而失敗。寫這份說明時（2026-12-12）npm 上最新的是 0.6.0，0.6.1 還沒發布，只有 `npm pack` 打出的套件，SHA-256 是 `3a56be340364ccb839eedf7f0b83771f26e9684bcaf8048422ce50e5d24929f2`（`TVBS-AI/tvbs-trends-alert` 的 `feat/cli-061` `05b3081`，CLI 審查後的版本，`src/` 與 `package.json` 和那個 commit 一樣）。CLI 再改時，要重新打包並換掉這個 SHA-256。發布時要發布這個檔案本身，不要重新打包。
- **CLI 的 `package.json` 寫著帶它的 skill 版本**（`tvbsTrends.skill`，0.6.0 寫的是 `trends-query` 0.3.0，0.6.1 寫的是 0.3.1）。CLI 叫 agent 更新時，就從這裡讀要更新到哪一版。兩邊要一起改：發新版 CLI 時，先決定哪一版 skill 帶它。
- **測試版**用來在 CLI 的新版本上 npm 之前，先在 RoomCord 走一次。它不會測到 npx 從 npm 安裝的那一段；那一段 News Radar 已經在 RoomCord 跑過。
- **測試版不會執行 CLI 印出的更新指令**：CLI 一律叫 agent 更新 `trends-query`，但測試版的 id 是 `trends-query-test`。測試版遇到這種訊息只告訴使用者。
- **測試版在拿到平台共用 key 的 agent 上，可能只能靠身分查到資料。** 共用的 key 只給 `trends.tvbs.ai`，測試版連的是 `trends.tvbs.dev`：CLI 先送身分，身分沒有被接受時改送環境變數裡的替身值，替身值不會被換成 key，伺服器回 401，CLI 說 RoomCord 提供的憑證被拒絕了，skill 停下來請使用者通知 AI 部門，不會改去配對。要測 key 這條路，那個 agent 的 `TVBS_TRENDS_API_KEY` 得是一把給 `trends.tvbs.dev` 的 key；沒有 key 的 agent 可以測配對那條路。測試環境接不接受 RoomCord 的身分，要看伺服器那一邊。這一項是從 CLI 的程式推論的，還沒有實際跑過。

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
2. 在這個 repo 開一個暫時的分支，把 CLI 套件 commit 成 `roomcord-test/tvbs-ai-tvbs-trends-0.6.1.tgz`，push 這個分支。
3. 取這個 commit 的 raw 網址：`https://raw.githubusercontent.com/TVBS-AI/tvbs-skills/<commit>/roomcord-test/tvbs-ai-tvbs-trends-0.6.1.tgz`。網址裡用 commit，不用分支的名稱，這樣網址上的檔案不會變。
4. 用這個網址打包測試版：

   ```bash
   python3 roomcord/tvbs-trends/pack_skill.py --pack <資料夾> --test --cli-tarball <CLI 套件.tgz> --cli-url <第 3 步的網址>
   ```

5. 把測試版的套件 commit 到同一個分支，成為第二個 commit。它不能和 CLI 套件放在同一個 commit：它的內容含有 CLI 套件那個 commit 的 hash。

`pack_skill.py` 確認 CLI 套件是 `@tvbs-ai/tvbs-trends@0.6.1`，算出 SHA-256，和網址一起填進測試版的 `scripts/test-cli.sh`。兩個打包的指令都印出寫出的 `<id>-<版本>.tgz` 與它的 SHA-256。

## 上架的流程

- **每一次上架到 market 都要擁有者在決策檔核准**，把測試版裝成私有 skill 也一樣。決策檔附上套件的網址與 SHA-256；核准之前不發布。
- **由擁有者的 Assistant 發布（agent-first）**。market 的 id 屬於發布它的 Assistant。用對話請 Assistant 做，不要繞過 Assistant 自己發布。
- **檔案以網址加 SHA-256 交給 Assistant**，不要把內容貼進訊息。在這個 repo 開一個暫時的分支，把套件 commit 成 `roomcord-test/<套件>.tgz`，給那個 commit 的 raw 網址。測試版照〈產生與打包〉的順序，和它的 CLI 套件放在同一個分支。發布後就可以刪掉 market 版的分支；測試版的分支要留到私下測試結束，因為每個裝了測試版的 agent 第一次執行時，才從這個分支下載 CLI。
- **Assistant 照它自己的上架流程做**：先放成草稿、跑檢查，給擁有者看，等擁有者在下一則訊息明確核准才發布。第一次是建立新的 skill，之後是發布新版本。
- **上架前的 key 檢查**：Assistant 上架前會找 key。一行裡只要有 `名稱=值` 或 `名稱: 值`（變數、YAML 的鍵、說明文字和註解都算），名稱含 secret、token、password、passwd 或 api key（`apikey`、`api_key`、`api-key`），值又像一把 key，它就擋下，要擁有者核准才能繼續。第一次上架時，當時套件裡的腳本有一個放正規表示式的 `TOKEN_SHAPE`，就因此被擋，後來改了名稱。放樣式或範例值的名稱，不要用這些字。`pack_skill.py` 打包時會用一個近似的規則先擋一次（`MARKET_KEY_CHECK`）；market 沒有公開它自己的規則，所以打包通過不代表 market 一定通過。CLI 輸出的 JSON 不要原樣寫進 skill：`token_path` 接著冒號與值，就符合這個規則。
- **版本發布後不能改**：每次上架都要升 `skill.json` 的版本。
- **已安裝的 agent 怎麼更新**：0.2.0 以前的 agent 不會自己更新，發新版後要請每個裝了的 agent 更新。0.3.0 起，伺服器要求更新的 CLI（HTTP 426，或回應的 `X-Client-Min`），或有更新的 CLI（`X-Client-Latest`）時，CLI 印出 `autoworker-hub-client skill update trends-query@<版本>`（只信 TVBS 的伺服器，426 要求的最低版本又比執行中的 CLI 新時才印），skill 讓 agent 照〈失敗時怎麼做〉的「更新 skill」執行這一個指令：發佈者已經核准，agent 自己的規則要求先問擁有者時才先問。所以伺服器開始要求新版之前，那一版 skill 要已經在 market 上。0.3.1 起 skill 寫明自己的版本（`pack_skill.py` 從 `skill.json` 帶入 `{{skill_version}}`），只執行比自己新的版本，一個對話最多執行一次更新指令：0.3.0 同版或降版也照做，可能在對話之間一再更新，或降回沒有自我更新規則的 0.1.0、0.2.0。CLI 不知道 agent 裝的是哪一版 skill，所以每發一版 CLI，它的 `tvbsTrends.skill` 都要指向一版新的 skill；指向同一版時，裝了那一版的 agent 會當作 CLI 沒給指令，請使用者找擁有者更新。
- **先私下測，再上架**：測試版裝成 Assistant 的私有 skill，在新的對話以同事的一句話發問，走完配對；再開一個新的對話，確認沿用同一把 key。有 RoomCord 的 key 那條路要在一個 room agent 和一個個人的 Assistant 上各走一次：兩種 agent 的環境不一定一樣（見〈還沒量過的事〉）。agent 的回覆不能當證據，要看伺服器的紀錄：配對的名稱、來源網路，以及之後的請求用的是哪一個身分或哪一把 key。

## CLI 用哪一種憑證

skill 不選路：每次都直接執行查詢的指令。只有要配對時，第 1 步才看 `TVBS_TRENDS_API_KEY` 有沒有設定（只印 `key=set` 或 `key=unset`）。CLI 0.6.1 在 RoomCord 的 agent 裡（`HOME` 在 `/var/lib/autoworker-hub/tenants/<tenant id>/` 下）這樣做：

1. 先送 RoomCord 的身分：header `X-Autoworker-Identity` 帶一個固定的替身值，RoomCord 的 egress proxy 把它換成簽過名的身分。伺服器接受（2xx）就是結果，不送 key。
2. 身分得到 401、403 或 503，或一個像 Hub 的 egress proxy 自己回的 502（沒有 `cf-ray` header，body 是非空的純文字，不是 JSON，也不以 `<` 開頭；2026-12-11 tenant 有 managed key、Hub 的身分卻沒有綁這個主機時，proxy 回的是「managed egress credential unavailable」），而且有 key 時，改送 key 再試一次：環境變數 `TVBS_TRENDS_API_KEY`，沒有的話用配對存下的 key，放在 `Authorization: Bearer`。
3. 其他的失敗（例如連不上、憑證沒有通過、429、500，以及其他的 502：TVBS Trends 的 Worker 回的 JSON、Google 前端的 HTML、空的 body、帶 `cf-ray` 的，那時 live 指令可能已經在 origin 跑過，重送會再爬一次 Google）就是結果，不改送 key。沒有 key 時，身分被拒絕就是結果：401 印 ``HTTP 401 Unauthorized — run `tvbs-trends auth login` …``，403 印 `HTTP 403 — TVBS Trends did not accept this agent's RoomCord identity …`。skill 看到 ``run `tvbs-trends auth login` `` 就配對。503 是服務或身分驗證暫時無法使用，CLI 不叫你配對，skill 也不配對。proxy 的 502 而且 body 正好是「managed egress credential unavailable」時，印 ``HTTP 502 Bad Gateway — RoomCord 的對外轉送擋下了這個 agent 的 RoomCord 身分…run `tvbs-trends auth login` 用 TVBS 帳號配對。``，skill 照「沒有可以用的憑證」配對：配對存下的 token 是一把 key，預期 proxy 會讓它過（還沒在 Hub 上量過，見〈還沒量過的事〉）。措辭不同的 502 印 `Request failed (HTTP 502): …`，skill 當作暫時的錯誤。

正式站 `trends.tvbs.ai` 從 2026-12-11 18:13Z 起已接受 Hub 身分（`HUB_ISSUERS=roomcord`），staging 也是。擋在前面的是 Hub：寫這份說明時它只替 `.dev` 換身分，所以 `.ai` 上第 1 步一律被拒（伺服器的 401，或 proxy 的 502），靠第 2 步的 key 或配對。Hub 加回 `.ai` 之後，skill 和 CLI 都不用改。

環境變數裡的 key 有兩種來源，skill 不分辨：

- **平台共用的 key**：RoomCord 的 Hub 替綁了這把 key 的 flavor 的每個 agent 設好。擁有者決定（2026-12-11）只綁一個新的 flavor（「TVBS 新聞情報」，預先裝好這個 skill），不綁基本的 flavor。註冊的內容：header `Authorization`，值的樣板 `Bearer {{KEY}}`，環境變數 `TVBS_TRENDS_API_KEY`，主機 `trends.tvbs.ai`。
- **擁有者自己設的 key**：擁有者在 RoomCord 的 managed egress 替一個 agent 設一把 Trends 的 key，這把 key 給它回答的每個人共用。credential 由擁有者自己設，這個 repo 不提供設定的工具。設定的方式：環境變數 `TVBS_TRENDS_API_KEY`，`provider` 必填；主機只填這一版連的主機（market 版 `trends.tvbs.ai`，測試版 `trends.tvbs.dev`），填了別的主機，替身值不會被換成 key；`authentication: bearer`，因為 Hub 只在 credential 設定的那一個 header 裡換替身值。0.2.0 要求這把 key 是 team key；0.6.0 版起的 CLI 對個人 key（`ttk_` 開頭）也接受 RoomCord 重新簽發的憑證，所以個人 key 也連得上。

key 被拒絕時：

- 值不是 `ttk_` 開頭、`HOME` 又是 Hub 的 tenant 時，CLI 當它是 RoomCord 提供的 key，印「RoomCord 提供的憑證（TVBS_TRENDS_API_KEY）被 TVBS Trends 拒絕了。這不是重新登入或配對能解決的，請通知 AI 部門。」skill 照這一句請使用者通知 AI 部門，不配對。
- 值是 `ttk_` 開頭，或 CLI 不認得 `HOME`：CLI 印的是要你執行 `auth login` 的那一句。skill 的配對第 1 步看到 `key=set` 就停下來，照「RoomCord 或擁有者給的 key 被拒絕」那一條請使用者通知 AI 部門或擁有者：配對存下的 key 用不到，因為環境變數優先。0.3.0 要等第 2 步 `auth login` 印出「注意：TVBS_TRENDS_API_KEY 有設定…」才停，那時 CLI 已經呼叫了 `POST /api/auth/connect/start`，用掉一次所有 RoomCord agent 共用的配對額度。0.3.1 的第 2 步仍然看這一句，當作第 1 步沒擋到時的備援：看到就不把網址和代碼給任何人。
- skill 也擋重複配對：剛配對好，再執行還是要你 `auth login`，就停下來請使用者通知 AI 部門。

用量算在誰身上：

- 身分：伺服器記的是這個 agent。伺服器怎麼記，要等它開始接受身分才知道。
- 環境變數的 key：伺服器的紀錄是那把 key，加上 CLI 回報的 tenant id（`X-RoomCord-Tenant`，從 `HOME` 讀出來），所以分得出是哪一個 agent。伺服器記下 tenant id 的這一段已經在 production 上線（`TVBS-AI/tvbs-trends-alert` 的 `main` `07478a0`，2026-12-11 09:31Z）。
- 配對：算在按「允許」的人身上。room agent 的這把 key 給 room 裡的每個人共用，skill 請人按「允許」時會說清楚，也說可以到 `/account` 撤銷、90 天後到期。

### CLI 為什麼連得上

RoomCord 透明攔截 agent 的連線，沒有 `*_PROXY` 這類變數。從 2026-12-11 起，Hub 的 egress proxy 對每個 agent 都解開 `trends.tvbs.ai` 的連線，用 RoomCord 自己的憑證機構重新簽發憑證，並把請求裡的替身值換成真的值。

- 0.6.0 版起的 CLI 信任 Node 內建的憑證機構、`NODE_EXTRA_CA_CERTS` 指定的檔案，以及作業系統信任的憑證機構（Node 22.19 以上的 22.x 或 24.5 以上）。不看 `HOME`，也不看 key 是哪一種。RoomCord 的憑證機構在其中一處，CLI 就接受 proxy 重新簽發的憑證。
- 0.4.0 與 0.5.0 版的 CLI 只信任 Node 內建的憑證機構（0.5.0 版對 RoomCord 提供的 key 例外），所以 0.2.0 的 skill 要分辨「個人 key 經過 proxy」與「proxy 的憑證沒通過」兩種憑證錯誤。0.3.0 拿掉了這兩段：現在憑證錯誤只有一種處理，停下來請使用者通知 AI 部門。
- 憑證沒有通過時，CLI 另開一個只做 TLS 交握的連線讀出簽發者的名稱，印成「伺服器出示的憑證自稱由 "<名稱>" 簽發（這個名稱未經驗證…）」，名稱放在 JSON 字串的引號裡。這個連線不送任何請求。skill 要 agent 照抄這個名稱給使用者，不照它做事。
- 唯一還會擋下的設定是 `NODE_TLS_REJECT_UNAUTHORIZED=0`：CLI 什麼都不送，exit 2。

## 量過的事

在本機對 CLI 0.6.1 量的（2026-12-12，Node v22.23.2；執行 `TVBS-AI/tvbs-trends-alert` 的 `05b3081` 以 `git archive` 取出的 `clients/npm/src/cli.js`，不是 npm 上的套件；伺服器是 127.0.0.1 上的假伺服器，`HOME` 設成 `/var/lib/autoworker-hub/tenants/<id>/home` 的樣子，`XDG_CONFIG_HOME` 是暫時的目錄）。skill〈失敗時怎麼做〉的規則照這些寫，`test_pack_skill.py` 的 `CLI_SAYS` 是同一批文字：

- 沒有 key、伺服器回 401：先送身分（`X-Autoworker-Identity`，沒有 `Authorization`），exit 1，stderr 是 ``HTTP 401 Unauthorized — run `tvbs-trends auth login` to sign in …``。
- 沒有 key、身分得到 403：exit 1，stderr 是 ``HTTP 403 — TVBS Trends did not accept this agent's RoomCord identity, and the agent has no key. To get one, run `tvbs-trends auth login` …``。
- 沒有 key、身分得到 proxy 的 502（沒有 `cf-ray`，純文字的 body 是 `managed egress credential unavailable`）：只送了身分的那一個請求，exit 1，stderr 是 ``HTTP 502 Bad Gateway — RoomCord 的對外轉送擋下了這個 agent 的 RoomCord 身分，請求沒有送到 TVBS Trends，而這個 agent 沒有 key。要取得 key，run `tvbs-trends auth login` 用 TVBS 帳號配對。``。`auth status` 印同一句，前面沒有 `HTTP 502 Bad Gateway — `。`auth login` 照常開始配對（`pending`）。
- 接著配對：再執行一次 `auth login --no-wait` 得到 `connected`；之後的查詢先送身分（502），再送配對存下的 token，200，exit 0。
- 沒有 key、措辭不同的純文字 502（`egress denied`）：查詢印 `Request failed (HTTP 502): egress denied`，`auth status` 印 `Request failed (HTTP 502：egress denied)`。有 key 時這種 502 會改送 key，200。
- 有 key、身分得到帶 `cf-ray` 的 502、HTML 的 502 或空 body 的 502：都只送一個請求，exit 1，stderr 依序是 `Request failed (HTTP 502): managed egress credential unavailable`、`Request failed (HTTP 502): <html>bad gateway</html>`、`Request failed (HTTP 502): no body`。
- 環境變數有 key、身分得到 proxy 的 502：送了兩個請求（先身分、再 `Authorization`），第二個是 200，exit 0。
- 身分得到 Worker 的 502（`{"detail":"TVBS Trends is temporarily unreachable"}`），有沒有 key 都一樣：只送一個請求，exit 1，stderr 是 `Request failed (HTTP 502): {"detail":"TVBS Trends is temporarily unreachable"}`。
- 環境變數是 team key 的樣子、伺服器一律回 401：送了兩個請求（先身分、再 `Authorization`），stderr 是 `HTTP 401 Unauthorized — RoomCord 提供的憑證（TVBS_TRENDS_API_KEY）被 TVBS Trends 拒絕了。…`。`auth login` 印同一句，前面沒有 `HTTP 401 Unauthorized — `，exit 1（0.6.0 量的）。
- 環境變數是 `ttk_` 開頭、伺服器一律回 401：查詢的 stderr 是要你 `auth login` 的那一句；`auth login --no-wait` 呼叫 `connect/start` 開始配對（`pending`），stderr 第一行是「注意：TVBS_TRENDS_API_KEY 有設定…」。
- 伺服器接受身分：`auth login` 印 `already_connected`，`source` 是 `roomcord-identity`，`token_path` 是 null，不配對；查詢只送一個請求。
- `connect/start` 回 503 `{"detail":"個人登入尚未啟用，請向 AI 部門取得團隊 API key"}`：`auth login` exit 1，stderr 是 `HTTP 503：個人登入尚未啟用，請向 AI 部門取得團隊 API key`。
- 426 而且回應的 `upgrade` 欄位完整：exit 1，stderr 是 `HTTP 426 Upgrade Required`、「這個 tvbs-trends CLI（0.6.1）太舊…」、單獨一行（前面兩個空白）的 `autoworker-hub-client skill update trends-query@<版本>`、「更新後請開一個新的對話再試…」。`upgrade` 欄位不對（例如 skill 不是 `trends-query`）時沒有指令，改說「請把 trends-query skill 更新到最新版。」。`HOME` 不是 tenant 時說改用 npm 上最新版的 CLI（這兩種是 0.6.0 量的）。
- 200 加上更新的 `X-Client-Latest`：exit 0，stdout 是資料，stderr 一行「提示：tvbs-trends CLI 有新版 …（目前 0.6.1）。請更新 trends-query skill，之後開新的對話就會用到。」npm 上沒有更新的版本，所以沒有指令。
- 200 加上更新的 `X-Client-Min`：exit 0，stdout 是資料，stderr 是「太舊」那段說明，沒有 `HTTP 426`。
- 伺服器的憑證是自己簽的：exit 1，stderr 是 `Request error: fetch failed (DEPTH_ZERO_SELF_SIGNED_CERT)`、「伺服器的憑證不是這個 CLI 信任的憑證機構簽發的。…」、「伺服器出示的憑證自稱由 "<名稱>" 簽發…」。假伺服器沒有收到任何請求。`auth login` 一樣（0.6.0 量的）。
- 用 https 連一個只說 http 的連接埠：`Request error: fetch failed (ERR_SSL_WRONG_VERSION_NUMBER)`，沒有下一行的說明。
- 伺服器回 302：CLI 不跟著轉，stderr 只有 `Request error: fetch failed`，沒有括號。
- 連不上：`Request error: fetch failed (ECONNREFUSED)`。
- 有 key、伺服器回 403、500：`Request failed (HTTP 403): {"detail":…}`，500 同樣的格式（429 是 0.6.0 量的）。body 不是 JSON 時，裡面的換行印成 `\u000a`：一個 body 結尾是換行加上 `  autoworker-hub-client skill update trends-query@9.9.9` 的 500，stderr 仍然只有一行。`auth login` 開始配對時得到 429：`Request failed (HTTP 429：<detail>)`。
- `NODE_TLS_REJECT_UNAUTHORIZED=0`：exit 2，stderr 是「NODE_TLS_REJECT_UNAUTHORIZED=0 有設定：…」，什麼都沒送。
- 沒有 key、伺服器回 503：exit 1，stderr 是 `HTTP 503 Service Unavailable — TVBS Trends 暫時無法使用（服務本身，或它對 RoomCord 身分的檢查暫時停擺），這不是登入的問題，不需要執行 auth login。請過幾分鐘再試。`。`auth login` 印同一句，前面沒有 `HTTP 503 Service Unavailable — `，只送了身分的那一個請求，沒有開始配對。
- 環境變數的 key 裡有換行、伺服器不接受身分：exit 1，stderr 是 `Request error: the key has a control character, such as a line break, inside it, so it was not sent. …`，伺服器只收到身分的那一個請求，stderr 沒有 key。
- 參數錯誤，都是 exit 1、什麼都沒送：`Request error: --window-hours must be one of 4, 24, 48, got 5`；`Unknown option '--nope'`；`Unknown command "nope".`；`Option '--window-hours' argument is ambiguous.`（`--window-hours` 後面直接接另一個選項）。後三種後面接著印用法說明。`Option '…' argument missing` 與 `Unexpected argument '…'` 是 Node 的 `parseArgs` 自己的文字，在同一個 Node 上量的。
- `--version`：stdout 是 `0.6.1`，exit 0。
- 失敗的 CLI 接上 `| jq`：整行的 exit 是 0，stdout 是空的，錯誤只在 stderr。所以 skill 要 agent 看 stderr，不看 exit code（0.6.0 量的，是 shell 的行為）。

之前量的，現在還成立的：

- **替身值**（News Radar，2026-12-02 起）：agent 的環境變數裡是替身值，開頭與長度和真的 key 一樣，SHA-256 不同。
- **header**（2026-12-11，一個設了 Trends key 的 room agent）：Hub 只換 agent 自己送出的替身值，不會自己加 header，而且只在 credential 設定的那一個 header 裡換。credential 設成 bearer 時：`Authorization: Bearer` 帶替身值是 200；放在 `X-API-Key` 是 401；不帶 header 是 401。
- **`HOME`**（同一個 agent）：`/var/lib/autoworker-hub/tenants/<tenant id>/home`。
- **tenant id 的紀錄**（2026-12-11，0.5.0 版的 CLI 在同一個 agent 上）：production 的紀錄是 `api_call principal=<team> context=rest claimed_tenant_id=<那個 agent 的 tenant id>`。0.6.0 與 0.6.1 版送 tenant id 的方式沒有變。
- **npm 的錯誤**：npx 裝不到套件時，npm 的錯誤最後一行是 `npm error A complete log of this run can be found in: <npm 的快取目錄>/_logs/…`。快取目錄預設在家目錄下，路徑裡有 tenant id，所以 skill 要 agent 轉述時拿掉路徑。

同一天（2026-12-11）查到 0.1.0 裝在 12 個 agent 上。

## 還沒量過的事

- **CLI 0.6.1 還沒有在 Hub 上跑過。** 上面的結果都是本機的假伺服器。proxy 的 502 是照 2026-12-11 在 Hub 上看到的回應做成的假回應。配對存下的 token 經過 Hub 的 proxy 能不能拿到 200，也還沒有在 Hub 上量過。上架之後，要在綁了共用 key 的 flavor 建出的 agent、沒有 key 的 room agent、個人的 Assistant 上，各以同事的一句話發問，看伺服器的紀錄。
- **Node 有沒有讀到 RoomCord 的憑證機構。** CLI 在 Node 22.19 以上的 22.x 或 24.5 以上會加入作業系統信任的憑證機構；更舊的 Node 只看內建的與 `NODE_EXTRA_CA_CERTS`。在 room agent 上量過 Node v24.22.3，個人的 Assistant 沒有量過。不信任時，每個請求都以憑證錯誤結束，skill 請使用者通知 AI 部門。
- **身分**：staging 已用 Hub 的真 token 驗過（2026-12-11 18:01Z，測試 tenant 只帶 stub 打 `whoami`，伺服器記下 `principal_kind=hub`）。正式站要等 Hub 替 `.ai` 換身分後才走得到。
- **配對後 proxy 也擋下 token**：CLI 會印 `Request failed (HTTP 502): managed egress credential unavailable`，skill 當成暫時的錯誤，不會交給 AI 部門。上架後在 Hub 上量。
- **CLI 印出指令的「有新版」與「不是最新版」**：要 npm 上有更新的版本、它的 `package.json` 又寫了 skill 的版本才會出現，本機量不到。這兩句的文字是從 CLI 的程式（`src/update.js`）讀出來的。
- **`autoworker-hub-client skill update trends-query@<版本>`** 還沒有 agent 照 skill 執行過：這個指令在 agent 裡能不能執行、執行時會不會要擁有者確認，都要在 Hub 上量。
- **`HOME` 不是 Hub 的樣子時**（例如 Hub 搬了目錄），CLI 不送身分，RoomCord 的 key 被拒絕時印的是要你 `auth login` 的那一句，更新的說明叫你改用 npm 上最新版的 CLI。skill 在配對第 1 步看到 `key=set` 就停下來，更新時告訴使用者 skill 要更新。這是推論。
- 所有 RoomCord 的 agent 共用一個對外 IP，所以全公司在 RoomCord 的配對共用伺服器每個網路的上限：一分鐘內開始 5 次，同時 10 個還沒完成。skill 遇到 429 會請人等幾分鐘，不會自己重試。
