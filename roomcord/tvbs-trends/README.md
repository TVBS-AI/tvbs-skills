# RoomCord 版的 trends-query

這個資料夾產生 RoomCord skill market 上的 `trends-query`：同仁在自己的 Assistant 或 room 的 agent 上安裝。RoomCord 已經替那個 agent 準備好 Trends 的 key 時，同仁問了就得到答案，不用配對，也不用做任何設定。RoomCord 沒有準備 key 的 agent，第一次使用時用公司帳號按一次「允許」，之後的對話直接用，90 天後 key 到期再配對一次。配對的做法照 News Radar 的 `newsradar-query`。

Claude Code 版（`plugins/tvbs-trends/skills/trends-query/`）是 API 說明的唯一來源：哪個問題用哪個指令、參數、回應信封、常見情境，都從那裡原樣帶入。RoomCord 版只另外寫 RoomCord 不一樣的地方：

- 一律連同一個伺服器，CLI 的版本固定，不用 `@latest`。
- 兩條路都用 CLI 查資料。skill 先檢查環境變數 `TVBS_TRENDS_API_KEY` 有沒有設，只印出 `key=set` 或 `key=unset`，不印出值。
- `key=set`：RoomCord 替這個 agent 準備了 key。直接執行查詢的指令，不配對，不執行 `auth login`。
- `key=unset`：用 CLI 配對一次，key 存在那個 agent 的家目錄。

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
| CLI | `npx -y @tvbs-ai/tvbs-trends@0.5.0`，從 npm | `scripts/test-cli.sh`：從指定的網址下載套件，SHA-256 不符就不執行 |
| 套件裡的檔案 | `SKILL.md`、`skill.yaml` | 再加上 `scripts/test-cli.sh` |
| 裝在哪裡 | skill market | 擁有者 Assistant 的私有 skill |

- **market 版要等固定的那一版 CLI 上了 npm 才能上架。** 它執行的是 `@tvbs-ai/tvbs-trends@0.5.0`；npm 上還沒有這一版時，每個請求都會因為 npx 裝不到而失敗。這一版在 2026-12-11 從 `TVBS-AI/tvbs-trends-alert` 的 `main`（`ba6c02f`）發布到 npm，先掛在 `next` 這個 dist-tag，之後才是 `latest`；寫明版本的安裝在兩種 tag 下都裝得到。
- **測試版**用來在 CLI 的新版本上 npm 之前，先在 RoomCord 走一次。它不會測到 npx 從 npm 安裝的那一段；那一段 News Radar 已經在 RoomCord 跑過。
- **測試版在拿到平台共用 key 的 agent 上查不到資料。** 共用的 key 只給 `trends.tvbs.ai`，測試版連的是 `trends.tvbs.dev`：檢查印出 `key=set`，替身值不會被換成 key，每個請求都是 401，skill 也不會改去配對。要測 `key=set` 那條路，那個 agent 的 `TVBS_TRENDS_API_KEY` 得是一把給 `trends.tvbs.dev` 的 key（見〈RoomCord 提供的 key〉）；`key=unset` 的 agent 可以測配對那條路。這一項是從下面量過的事推論的，還沒有實際跑過。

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
2. 在這個 repo 開一個暫時的分支，把 CLI 套件 commit 成 `roomcord-test/tvbs-ai-tvbs-trends-0.5.0.tgz`，push 這個分支。
3. 取這個 commit 的 raw 網址：`https://raw.githubusercontent.com/TVBS-AI/tvbs-skills/<commit>/roomcord-test/tvbs-ai-tvbs-trends-0.5.0.tgz`。網址裡用 commit，不用分支的名稱，這樣網址上的檔案不會變。
4. 用這個網址打包測試版：

   ```bash
   python3 roomcord/tvbs-trends/pack_skill.py --pack <資料夾> --test --cli-tarball <CLI 套件.tgz> --cli-url <第 3 步的網址>
   ```

5. 把測試版的套件 commit 到同一個分支，成為第二個 commit。它不能和 CLI 套件放在同一個 commit：它的內容含有 CLI 套件那個 commit 的 hash。

`pack_skill.py` 確認 CLI 套件是 `@tvbs-ai/tvbs-trends@0.5.0`，算出 SHA-256，和網址一起填進測試版的 `scripts/test-cli.sh`。兩個打包的指令都印出寫出的 `<id>-<版本>.tgz` 與它的 SHA-256。

## 上架的流程

- **每一次上架到 market 都要擁有者在決策檔核准**，把測試版裝成私有 skill 也一樣。決策檔附上套件的網址與 SHA-256；核准之前不發布。
- **由擁有者的 Assistant 發布（agent-first）**。market 的 id 屬於發布它的 Assistant。用對話請 Assistant 做，不要繞過 Assistant 自己發布。
- **檔案以網址加 SHA-256 交給 Assistant**，不要把內容貼進訊息。在這個 repo 開一個暫時的分支，把套件 commit 成 `roomcord-test/<套件>.tgz`，給那個 commit 的 raw 網址。測試版照〈產生與打包〉的順序，和它的 CLI 套件放在同一個分支。發布後就可以刪掉 market 版的分支；測試版的分支要留到私下測試結束，因為每個裝了測試版的 agent 第一次執行時，才從這個分支下載 CLI。
- **Assistant 照它自己的上架流程做**：先放成草稿、跑檢查，給擁有者看，等擁有者在下一則訊息明確核准才發布。第一次是建立新的 skill，之後是發布新版本。
- **上架前的 key 檢查**：Assistant 上架前會找 key。一行裡只要有 `名稱=值` 或 `名稱: 值`（變數、YAML 的鍵、說明文字和註解都算），名稱含 secret、token、password、passwd 或 api key（`apikey`、`api_key`、`api-key`），值又像一把 key，它就擋下，要擁有者核准才能繼續。第一次上架時，當時套件裡的腳本有一個放正規表示式的 `TOKEN_SHAPE`，就因此被擋，後來改了名稱。放樣式或範例值的名稱，不要用這些字。`pack_skill.py` 打包時會用一個近似的規則先擋一次（`MARKET_KEY_CHECK`）；market 沒有公開它自己的規則，所以打包通過不代表 market 一定通過。
- **版本發布後不能改**：每次上架都要升 `skill.json` 的版本。
- **已安裝的 agent 不會自動更新**：發新版後，請每個裝了的 agent 自己更新。
- **先私下測，再上架**：測試版裝成 Assistant 的私有 skill，在新的對話以同事的一句話發問，走完配對；再開一個新的對話，確認沿用同一把 key。`key=set` 那條路要在一個 room agent 和一個個人的 Assistant 上各走一次：兩種 agent 的環境不一定一樣（見〈還沒量過的事〉）。agent 的回覆不能當證據，要看伺服器的紀錄：配對的名稱、來源網路，以及之後的請求用的是哪一把 key。

## RoomCord 提供的 key

skill 只看環境變數 `TVBS_TRENDS_API_KEY` 有沒有設。有設（`key=set`）時有兩種來源，skill 不分辨，做法一樣：

- **平台共用的 key**：RoomCord 的 Hub 替綁了這把 key 的 flavor 的每個 agent 設好，同仁和 agent 的擁有者都不用做任何事。寫這份說明時（2026-12-11）這把 key 還沒有註冊到 Hub；擁有者決定只綁一個新的 flavor（「TVBS 新聞情報」，預先裝好這個 skill），不綁基本的 flavor。要註冊的內容已經定好：header `Authorization`，值的樣板 `Bearer {{KEY}}`，環境變數 `TVBS_TRENDS_API_KEY`，主機 `trends.tvbs.ai`。其他 flavor 的 agent 沒有這把 key，所以配對那條路完整保留。
- **擁有者自己設的 key**：擁有者在 RoomCord 的 managed egress 替一個 agent 設一把 Trends 的 team key，這把 key 給它回答的每個人共用。credential 由擁有者自己設，這個 repo 不提供設定的工具。Hub 的管理者在 2026-12-11 查到，自己設了 `TVBS_TRENDS_API_KEY` 的 agent 只有一個：這個 skill 的擁有者示範用的 room agent，設的是 `Authorization` 與 `Bearer {{KEY}}`。

credential 這樣設，兩種來源都一樣：

- 環境變數 `TVBS_TRENDS_API_KEY`，`provider` 必填。
- 主機只填這一版連的主機：market 版 `trends.tvbs.ai`，測試版 `trends.tvbs.dev`。填了別的主機，替身值不會被換成 key，伺服器回 401。
- `authentication: bearer`。Hub 只在 credential 設定的那一個 header 裡換替身值，CLI 在 RoomCord 的 agent 裡送的就是 `Authorization: Bearer`。
- 要是 team key，不能是個人 key（`ttk_` 開頭）。替身值和真的 key 開頭一樣，CLI 看到 `ttk_` 開頭的值就只信任 Node 內建的憑證機構，不接受 RoomCord 重新簽發的憑證：每個請求都是 exit 1，stderr 是 `Request error: fetch failed (UNABLE_TO_VERIFY_LEAF_SIGNATURE)`，下一行有「這個 CLI 只信任 Node 內建的憑證機構（不理會 NODE_EXTRA_CA_CERTS）」。skill 在 `key=set` 時看到這一句，就告訴使用者這個 agent 的 managed egress 設的是個人 key，要請設定的人換成 AI 部門給的 team key 或把它拿掉，然後停下來，不配對。0.1.0 用 curl 送請求，沒有這個限制；設了個人 key 的擁有者要換成 team key，或拿掉自己設的 credential、改用平台共用的 key。
  - skill 不看 key 的值，這個判斷是從那一句訊息推出來的。它假設 CLI 認得這是 Hub 的 tenant（`HOME` 在 `/var/lib/autoworker-hub/tenants/<tenant id>/` 裡）：`HOME` 在別的地方時，team key 也會得到同一句訊息。
  - 同樣是憑證錯誤，stderr 的下一行是「這個環境的憑證由 RoomCord 提供…」時，key 沒有問題，是 Node 不信任 RoomCord 重新簽發的憑證：skill 請使用者通知 AI 部門。

用量算在誰身上：

- `key=set`：伺服器的紀錄是 RoomCord 的那把 key（平台共用的 key，或擁有者設的 team key），加上 CLI 回報的 tenant id，所以分得出是哪一個 agent。個人 key 不會經過這條路，也分不出是 room 裡的哪一個人問的。伺服器記下 tenant id 的這一段已經在 production 上線（`TVBS-AI/tvbs-trends-alert` 的 `main` `07478a0`，2026-12-11 09:31Z），見〈量過的事〉。
- 配對：和 0.1.0 一樣，算在按「允許」的人身上。
- 已經配對過的 agent 之後拿到 RoomCord 的 key 時，`TVBS_TRENDS_API_KEY` 優先。配對的那把個人 key 留在 agent 的家目錄，不再使用；按「允許」的人可以到 `https://trends.tvbs.ai/account` 撤銷。

### CLI 為什麼連得上

RoomCord 透明攔截 agent 的連線，沒有 `*_PROXY` 這類變數。對設了 key 的主機，Hub 的 egress proxy 解開連線，把替身值換成真的 key，再用 RoomCord 自己的憑證機構重新簽發這個主機的憑證。沒有設 key 的主機，憑證是主機自己的。

- CLI 從 0.4.0 版起只信任 Node 內建的憑證機構，不理會 `NODE_EXTRA_CA_CERTS`，所以連不上 RoomCord 重新簽發憑證的主機。0.1.0 因此在 `key=set` 時不執行 CLI，改用 curl 的腳本 `scripts/trends.sh`。
- 0.5.0 版多了一個例外：`HOME` 在 Hub 的 tenant 目錄（`/var/lib/autoworker-hub/tenants/<tenant id>/`）裡，這次要送的又是環境變數 `TVBS_TRENDS_API_KEY` 的值（沒有 `--api-key`，值不是 `ttk_` 開頭）時，CLI 照 Node 原本的設定信任憑證機構。RoomCord 的憑證機構在 Node 信任的清單裡（例如放在 `NODE_EXTRA_CA_CERTS`）時，CLI 就接受 RoomCord 重新簽發的憑證。在一個 room agent 上量過連得上；個人的 Assistant 還沒有量過（見〈還沒量過的事〉）。這是 0.2.0 在 `key=set` 時執行 CLI 的依據。
- `HOME` 在 Hub 的 tenant 目錄裡時，CLI 送往 TVBS 伺服器的每個請求都加上 `X-RoomCord-Tenant`，值是從 `HOME` 讀出來的 tenant id。用的是哪一把 key 都一樣，配對的 agent 也送。tenant id 由程式填，模型不經手，也沒有參數或其他變數可以改它。curl 的腳本不送這個 header，伺服器分不出是哪個 agent：這是 0.2.0 不再用腳本的原因。
- 其他情況和 0.4.0 版一樣：`--api-key`、配對存下的個人 key、`ttk_` 開頭的環境變數，都只信任 Node 內建的憑證機構。`key=unset` 的 agent 配對後用的是個人 key，所以只在主機的憑證是它自己的時候連得上。
- `auth login` 在上面那個例外裡不配對：它問伺服器這把 key 是誰的，印出 `already_connected`。那把 key 被拒絕（401）時，CLI 說 RoomCord 提供的憑證被拒絕了，要通知 AI 部門；配對解決不了，因為環境變數優先於配對存下的 key。

## 量過的事

News Radar 在 RoomCord 量的（2026-12-02 起，在 News Radar 自己的主機上）：

- **替身值**：agent 的環境變數裡是替身值，開頭與長度和真的 key 一樣，SHA-256 不同。從格式分不出替身值與 key，所以 skill 只看這個變數有沒有設。
- **header**：`Authorization: Bearer <替身值>` 配上 `authentication: bearer`，伺服器的紀錄是真的 key；不帶 header、帶自己編的同形狀 key、key 撤銷之後，都是 401。
- **TLS**：系統的憑證庫、`CURL_CA_BUNDLE` 與 `SSL_CERT_FILE` 都信任 RoomCord 的憑證機構，所以 curl 連得上設了 key 的主機。

在 Hub 上對 Trends 量的（2026-12-11，一個設了 Trends key 的 room agent，Node v24.22.3）：

- agent 的 `HOME` 是 `/var/lib/autoworker-hub/tenants/<tenant id>/home`。
- 0.4.0 版的 CLI 在設了 key 的主機上連不上：`UNABLE_TO_VERIFY_LEAF_SIGNATURE`。
- Hub 只換 agent 自己送出的替身值，不會自己加 header，而且只在 credential 設定的那一個 header 裡換。credential 設成 bearer 時：`Authorization: Bearer` 帶替身值是 200；同一個替身值放在 `X-API-Key` 是 401；不帶 header 是 401。

同一天查到 0.1.0 裝在 12 個 agent 上。

在 Hub 上對 CLI 0.5.0 量的（2026-12-11 11:03Z，同一個 room agent，擁有者在 managed egress 設了一把 team key，credential 是 bearer；CLI 從 npm 的 `next` 安裝）：

- `auth status`（以 npx 從 `/` 執行，版本用 dist-tag `next` 指定，裝到的是 0.5.0）：exit 0，stdout 是 `{"source":"TVBS_TRENDS_API_KEY","kind":"team","name":"<team>"}`，stderr 是空的。
- `latest --window-hours 4`（同樣的執行方式）：exit 0，stdout 是回應的信封，stderr 是空的。
- production 的伺服器對這兩個請求各有一筆紀錄：`api_call principal=<team> context=rest claimed_tenant_id=<那個 agent 的 tenant id>`。所以 CLI 接受了 RoomCord 重新簽發的憑證，`Authorization` 裡的替身值被換成 key，tenant id 也記到了。

在 production 的伺服器量的（2026-12-11，`main` `07478a0` 上線之後）：

- 共用的 key 放在 `Authorization: Bearer`、再帶 `X-RoomCord-Tenant: <id>` 的請求，紀錄是 `api_call principal=roomcord-shared context=rest claimed_tenant_id=<id>`。tenant id 是請求自己報的，只用來統計。

在本機對 CLI 0.5.0 量的（2026-12-11，Node v22.23.2，npm 10.9.8；伺服器在 127.0.0.1，憑證機構與 key 都是隨手編的）。skill〈出錯時〉與〈一定要遵守〉的規則照這些寫：

- `HOME` 在 Hub 的 tenant 目錄裡、變數的值是 `ttk_` 開頭、簽發伺服器憑證的機構放在 `NODE_EXTRA_CA_CERTS`：exit 1，stderr 是 `Request error: fetch failed (UNABLE_TO_VERIFY_LEAF_SIGNATURE)`，下一行是「伺服器的憑證不是 Node 內建的憑證機構簽發的。這個 CLI 只信任 Node 內建的憑證機構（不理會 NODE_EXTRA_CA_CERTS）…」。
- 同一個 `HOME`、值不是 `ttk_` 開頭、Node 不信任那個憑證機構：exit 1，第一行一樣，下一行是「伺服器的憑證不是 Node 目前信任的憑證機構簽發的（包含 NODE_EXTRA_CA_CERTS 加進來的）。這個環境的憑證由 RoomCord 提供…」。
- 同一個 `HOME`、值不是 `ttk_` 開頭、Node 信任那個憑證機構：請求帶 `Authorization: Bearer` 與 `X-RoomCord-Tenant`，沒有 `X-API-Key`。
- 失敗的 CLI 接上 `| jq`：整行的 exit 是 0，stdout 是空的，錯誤只在 stderr。成功、但 jq 篩選之後沒有東西時，exit 也是 0，stdout 與 stderr 都是空的。所以 skill 要 agent 看 stderr，不看 exit code。
- npx 裝不到套件時，npm 的錯誤最後一行是 `npm error A complete log of this run can be found in: <npm 的快取目錄>/_logs/…`。快取目錄預設在家目錄下，路徑裡有 tenant id，所以 skill 要 agent 轉述時拿掉路徑。
- `npx -y` 第一次從本機的套件檔安裝（離線）時，stderr 沒有東西。npm 在別的情況會不會印 `npm warn`、`npm notice` 沒有量過；skill 把只有這類提示的 stderr 當成成功。

## 還沒量過的事

- **這份 skill 的文字還沒有在 `key=set` 的 agent 上從頭走過。** 上面量的是 CLI 的兩個指令，不是 agent 照 `SKILL.md` 回答一個問題。上架之後要在綁了共用 key 的 flavor 建出的 agent 上以同事的一句話發問，確認不配對就得到答案，伺服器的紀錄是 `principal=roomcord-shared` 加那個 agent 的 tenant id。
- **個人的 Assistant 上 Node 信不信任 RoomCord 的憑證機構。** 量過連得上的只有一個 room agent（Node 怎麼得到那個憑證機構沒有查，可能是 `NODE_EXTRA_CA_CERTS`）。個人的 Assistant（tenant id 是 `u` 開頭）沒有量過，`HOME` 是不是同一種路徑也沒有量過。照擁有者 2026-12-11 的決定，個人的 Assistant 不會拿到共用的 key，所以目前走不到這裡；之後要讓 Assistant 也有 key 時，先在一個 Assistant 上走一次 `key=set` 這條路。Node 不信任時，每個請求都以憑證錯誤結束，stderr 說「這個環境的憑證由 RoomCord 提供」，skill 請使用者通知 AI 部門。
- **共用的 key 註冊之後，0.1.0 的 agent** 照它的 `scripts/trends.sh` 應該也查得到，因為腳本送的就是 `Authorization: Bearer`；但腳本不送 tenant id，伺服器分不出是哪個 agent。這是推論，註冊之後才量得到。
- **`key=unset` 的 agent 在共用的 key 註冊之後還連不連得上**：沒有量過。Hub 如果連沒有拿到 key 的 agent 也重新簽發 `trends.tvbs.ai` 的憑證，配對那條路會以憑證錯誤結束，skill 會停下來告訴使用者。
- 所有 RoomCord 的 agent 共用一個對外 IP，所以全公司在 RoomCord 的配對共用伺服器每個網路的上限：一分鐘內開始 5 次，同時 10 個還沒完成。skill 遇到 429 會請人等幾分鐘，不會自己重試。
