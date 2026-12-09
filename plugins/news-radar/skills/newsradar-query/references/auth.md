在這個 skill 裡一律用 SKILL.md 說的 CLI（或備用的 `scripts/nra.sh`）送出；下面的 curl 指令不檢查主機，不要直接執行。CLI 與腳本都不顯示回應的 header，所以下面說看 `Retry-After` 的地方，改等 429 的 `error.hint` 寫的秒數。

# 驗證與 key

## 目錄

- 帶上 key
- scope
- 取得 key
- 401、403、429
- 限流
- 選用的 header
- key 外洩時
- POST /v1/auth/pairings：開始配對
- POST /v1/auth/pairings/poll：輪詢配對
- GET /v1/auth/whoami：這把 key 是誰的
- GET /v1/auth/keys：列出自己的 key
- DELETE /v1/auth/keys/{key_id}：撤銷自己的一把 key

## 帶上 key

`/v1/openapi.json`、`/v1/auth/pairings` 與 `/v1/auth/pairings/poll` 以外，`/v1/` 底下的每個請求都帶 header `Authorization: Bearer <key>`。`Bearer` 不分大小寫（`bearer` 也可以）。這些請求沒有這個 header，或它不是這個寫法，一律回 401。公開文件（`/llms.txt` 與它連到的各頁，包括 OpenAPI 文件 `/v1/openapi.json`）不需要 key，帶了也一樣。

key 只能用在發給它的那個環境：每個環境的 key 開頭不同，拿另一個環境的 key 呼叫會回 401，`hint` 寫出這個環境的 key 以什麼開頭。

要設定的兩個環境變數：

- `NEWSRADAR_API_URL`：API 的網址，也就是 `/llms.txt` 所在的網址去掉 `/llms.txt`（結尾不加 `/`）。
- `NEWSRADAR_API_KEY`：你的 key（team key 放這裡；以配對取得的個人 key 由 CLI 存在它自己的檔案裡、由它帶上，不必設定這個變數）。

在 Windows 上，各端點參考裡的 curl 指令是 POSIX shell（bash）的寫法，要在 Git Bash（Git for Windows 附的）裡執行，不是 PowerShell 或 cmd；兩個變數也要讓 Git Bash 讀得到。把它們設成 Windows 的使用者環境變數，之後開的 Git Bash 與其他程式都讀得到；設定 key 時不要用把值寫在指令列的方式。只在目前這個 Git Bash 視窗裡用時，可以這樣設定，key 在 `read` 等待時輸入，不會顯示，也不會留在指令紀錄裡：

```bash
export NEWSRADAR_API_URL="<API 的網址>"
read -rs NEWSRADAR_API_KEY && export NEWSRADAR_API_KEY
```

〈取得 key〉的 CLI 指令是 POSIX shell（bash 或 zsh）的寫法；在別的 shell（例如 Windows 上）照同樣的重點改寫：從 checkout 管不到的目錄執行同一個釘住版本的 `npx -y @tvbs-ai/newsradar@0.2.1 …`，body 從 stdin 或以絕對路徑送。

各端點參考裡的指令都這樣送 key：用 shell 內建的 `printf` 從 `NEWSRADAR_API_KEY` 讀出，經 stdin 交給 curl（`-K -`），key 不會出現在任何程序的參數裡。自己寫程式時也一樣從環境變數讀，不要寫進程式碼或指令列。

## scope

需要 key 的端點各要求一個 scope：

- `articles:read`：搜尋與取得文章、找相關報導、查合法的來源與分類值（dimensions）。
- `sources:read`：來源清單、每個來源的狀態與擷取紀錄。

| 端點 | 需要的 scope |
|---|---|
| `GET /v1/dimensions/{name}` | `articles:read` |
| `GET /v1/trends/keywords` | `articles:read` |
| `POST /v1/articles/search` | `articles:read` |
| `GET /v1/articles/feed` | `articles:read` |
| `GET /v1/articles` | `articles:read` |
| `POST /v1/articles/lookup` | `articles:read` |
| `POST /v1/articles/similar` | `articles:read` |
| `POST /v1/stats/articles` | `articles:read` |
| `GET /v1/sources` | `sources:read` |
| `GET /v1/sources/{source_id}` | `sources:read` |
| `GET /v1/runs` | `sources:read` |

## 取得 key

key 只發給 TVBS 同仁，個人 key 要以 TVBS 的公司帳號登入才能取得。人與替人工作的 agent 用個人 key（`nrp_` 開頭），以配對取得：agent 執行 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth login --no-wait)`，把它印出的網址與代碼交給人；人打開網址、以公司帳號登入，核對代碼與名稱後按允許；agent 再執行一次 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth login --no-wait)`，key 就存進 CLI 自己的檔案，之後以 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 request <METHOD> <path>)` 送出請求。CLI 的每個子指令都照這個寫法執行，例如 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth status)` 與 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth logout)`；括號裡的目錄是 `/`，所以相對的 `--data @<檔案>` 以 `/` 為準：body 用 `--data -` 從 stdin 送（在 `)` 後面接 `< <檔案>`），或寫檔案的絕對路徑。這些指令是 POSIX shell 的寫法。key 不經過對話：不要印出它，也不要貼進對話。個人 key 90 天到期。不用了或疑似外洩時，到 API 網址的 `/account` 頁撤銷它（或執行 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth logout)`），之後再配對一次。給服務與 CI 用的 team key 向 TVBS AI 部門申請（`nra_` 開頭），並說明需要哪些 scope；把它放進環境變數 `NEWSRADAR_API_KEY`，不要寫進程式或 commit。

## 401、403、429

- **401 `unauthenticated`**：沒帶 key、header 的寫法不對、key 無效（不存在、已撤銷，或屬於另一個環境），或已過期（`hint` 寫出到期日）。回應帶 header `WWW-Authenticate: Bearer`。原樣重送一樣會失敗：確認 `NEWSRADAR_API_KEY` 有設定、用的是這個環境的 key；已撤銷或過期的 key 照上面〈取得 key〉換一把。
- **403 `permission_denied`**：key 有效，但少了這個端點要的 scope，`hint` 寫出缺哪一個。改用有這個 scope 的 key；不要換端點或換寫法重試。
- **429 `rate_limited`**：超過每分鐘的次數（見〈限流〉）。等回應 header `Retry-After` 的秒數之後再送。

三種錯誤的 `hint` 都寫出怎麼修；所有錯誤代碼與處理方式見錯誤頁（`/docs/reference/errors.md`）。

## 限流

每把 key 每分鐘約 60 次：一開始可以連續送出約 60 次，用掉的次數隨時間平均補回，一分鐘補回 60 次。回 401、403 的請求不算次數；通過驗證與 scope 檢查的請求都算，包含回 400 的。超過時回 429，header `Retry-After` 是要等的秒數，`hint` 也寫出這把 key 每分鐘的上限。要查很多篇文章時，用 `POST /v1/articles/lookup` 一次查（最多 100 個 id 或網址），或放慢頻率。

公開文件不算在 key 的次數裡，另有所有呼叫端共用的上限（帶不帶 key 都一樣）：讀 `/` 與 `/llms.txt` 共用一個，讀其他文件（包括 `/v1/openapi.json`）共用另一個。超過時同樣回 429，`hint` 寫出那個上限，`Retry-After` 是要等的秒數。帶 `If-None-Match`（上次回應的 `ETag`）而內容沒變時回 304，不算次數。

次數由服務的每個執行個體（instance）各自計算：上限是每個執行個體大約的次數，不是整個服務保證的總上限，以回應為準。

## 選用的 header

- `X-Agent-Run-Id`：同一件工作的每個請求都帶同一個值，例如這次 agent 執行的 id。
- `X-Client`：你的程式名稱與版本，例如 `my-agent/1.2`。

這兩個 header 只記進服務的請求紀錄（各保留前 200 個字元），讓 TVBS AI 部門在你回報問題時找到同一件工作的所有請求；它們不影響回應。每個回應都有 header `X-Request-Id`；JSON 回應裡的 `request_id`（成功時在 `meta`，失敗時在 `error`）與它是同一個值。回報問題時附上它。

## key 外洩時

key 疑似外洩（貼進了對話、寫進了程式或 commit、出現在 log 或分享出去的輸出裡）時，立刻停止使用並撤銷它。自己以配對取得的，到 API 網址的 `/account` 頁撤銷，之後重新配對；team key 通知 TVBS AI 部門撤銷它。撤銷之後，用那把 key 的請求一律回 401。

## POST /v1/auth/pairings：開始配對

不需要 key。

agent 呼叫，不需要 key。回 `device_code`（只有你知道，用來輪詢）與 `user_code`：請使用者開 `verification_uri_complete`（或開 `verification_uri` 再輸入 `user_code`），用公司帳號登入並核對代碼後按允許。之後每隔 `interval` 秒用 `POST /v1/auth/pairings/poll` 輪詢；輪詢到使用者允許，回應就帶著 key。`expires_in` 秒（10 分鐘）內沒有人核准，配對就失效。每個網路每分鐘最多 5 次，每個執行個體每分鐘最多 30 次。

### Request body

型別 `StartBody`：開始配對的請求。

| 欄位 | 型別 | 必填 | 預設 | 說明 |
|---|---|---|---|---|
| `client_name` | `string｜null` | 否 |  | 你（agent 或工具）的名稱，例如 `claude-code`：核准的人會在頁面上看到它。最多 40 個字，控制字元與 `<`、`>` 會被去掉，太長的部分會被截掉。限制：最長 200 個字元。 |
| `scopes` | `array<string>｜null` | 否 |  | 要的 scope：`articles:read`、`sources:read` 其中的幾個；不給就是 `articles:read`。核准的人會在頁面上看到你要什麼。限制：至少 1 個。 |

只接受上表的欄位，多帶的回 400 invalid_argument，`field` 是那個欄位的路徑（例如 `filters.xxx`）。

### 回應

成功時回 200。

型別 `StartResponse`：開始配對的回應。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `meta` | `<Meta>` | 這次請求的資訊。 |
| `data` | `<StartedPairing>` | 配對的資料；沒有任何一個欄位是 key。 |

### Meta

每個成功的回應都有的 meta：這次請求的資訊。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `request_id` | `string` | 這次請求的 id，也在 header X-Request-Id；回報問題時附上。 |
| `took_ms` | `integer` | 服務處理這次請求的毫秒數。 |
| `warnings` | `array<string>` | 請求照常完成，但結果可能因此與預期不同（例如篩選值不存在時結果是空的）；每次都要檢查。每個值的意思與該怎麼做列在文件的 x-newsradar-warnings。 |

### StartedPairing

一筆等使用者允許的配對。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `device_code` | `string` | 只有你知道的祕密，用來輪詢（POST /v1/auth/pairings/poll）；不要給使用者看，不要寫進對話、檔案或指令列。 |
| `user_code` | `string` | 給使用者看的代碼（XXXX-XXXX）：請使用者在 verification_uri 的頁面核對。 |
| `verification_uri` | `string` | 使用者要開的網址（不含代碼）。 |
| `verification_uri_complete` | `string` | 已帶上代碼的網址：代碼在 # 後面，不會送到伺服器。 |
| `expires_in` | `integer` | device_code 與 user_code 還有幾秒有效（600）。 |
| `interval` | `integer` | 輪詢的最短間隔（秒）：比這快回 429 slow_down。 |

### 範例

#### 開始配對

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings" -H 'Content-Type: application/json' -d '{"client_name": "claude-code", "scopes": ["articles:read"]}'
```

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_ed0a055f5b1123646a446c6cd50b0607",
    "took_ms": 12,
    "warnings": []
  },
  "data": {
    "device_code": "<device_code：只在這一次回應出現>",
    "user_code": "K7QF-2M9D",
    "verification_uri": "<API 的網址>/pair",
    "verification_uri_complete": "<API 的網址>/pair#K7QF-2M9D",
    "expires_in": 600,
    "interval": 5
  }
}
```

#### 要了個人 key 拿不到的 scope

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings" -H 'Content-Type: application/json' -d '{"scopes": ["everything"]}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "要的 scope 不在個人 key 可以取得的範圍內",
    "hint": "可以要的 scope：articles:read、sources:read",
    "retryable": false,
    "field": "scopes",
    "request_id": "req_0f5e56983623ea2e76e40718a68e9407"
  }
}
```

#### 個人登入沒有開啟

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings" -H 'Content-Type: application/json' -d '{}'
```

回應：HTTP 503

```json
{
  "error": {
    "code": "backend_unavailable",
    "message": "個人 key 暫時無法使用",
    "hint": "稍後重試；持續發生請回報 request_id",
    "retryable": true,
    "field": null,
    "request_id": "req_ede9ee23b2eb865405561b53931198e2"
  }
}
```

### 可能的錯誤

- `400`：請求不合法：參數、cursor 或時間範圍有問題；error.hint 說明怎麼修正。
- `429`：超過每分鐘的次數；依 Retry-After 等待後再送。
- `500`：服務端的錯誤；回報問題時附上 request_id。
- `503`：個人登入沒有開啟，或 key 的儲存暫時無法使用；稍後再送。

每個 `code` 的意思、能不能重試與怎麼修，見錯誤頁（`/docs/reference/errors.md`）。

## POST /v1/auth/pairings/poll：輪詢配對

不需要 key。

agent 呼叫，不需要 key（`device_code` 就是憑證）。還在等使用者時回 `status: pending`；使用者允許後回 `status: approved`，附上 `api_key`：**只有這一次回應會有它**，立刻存起來，不要印出。每隔 `interval` 秒輪詢一次，比這快回 429 `slow_down`。使用者拒絕、配對過期或 key 已領走之後，都回 404 `expired_token` 或 403 `access_denied`，要重新開始配對。

### Request body

型別 `PollBody`：輪詢的請求。

| 欄位 | 型別 | 必填 | 預設 | 說明 |
|---|---|---|---|---|
| `device_code` | `string` | 是 |  | 開始配對時回的 `device_code`，原樣帶回。限制：最長 100 個字元。 |

只接受上表的欄位，多帶的回 400 invalid_argument，`field` 是那個欄位的路徑（例如 `filters.xxx`）。

### 回應

成功時回 200。

型別 `PollResponse`：輪詢的回應。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `meta` | `<Meta>` | 這次請求的資訊。 |
| `data` | `<PollResult>` | 輪詢的結果。 |

已在本頁前面列出的型別：`Meta`。

### PollResult

輪詢的結果：還在等，或已核准並附上 key。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `status` | `enum(pending, approved)` | pending：還在等使用者（過 interval 秒再輪詢）。approved：使用者已允許，下面的欄位都有值。 |
| `api_key` | `string｜null` | 個人 key。只在 approved 的這一次回應出現，之後無法再取得；收到後立刻存起來（見驗證頁），不要印出。可能不出現。 |
| `key_id` | `string｜null` | 這把 key 的 id：用來列出與撤銷，不是 key 本身。可能不出現。 |
| `scopes` | `array<string>｜null` | 這把 key 的 scope。可能不出現。 |
| `expires_at` | `string｜null` | 這把 key 到期的時間（UTC）；之後要重新配對。可能不出現。 |
| `user` | `<PollUser>｜null` | 這把 key 屬於誰。可能不出現。 |

### PollUser

核准這次配對的人。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `name` | `string` | 姓名。 |
| `email` | `string` | 公司 email。 |

### 範例

#### 使用者還沒允許

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_d4d62646527e3440cb13051ea21f859b",
    "took_ms": 12,
    "warnings": []
  },
  "data": {
    "status": "pending"
  }
}
```

#### 使用者已允許：領走 key

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_c36b9df73742f3b5125de1958fc08a12",
    "took_ms": 12,
    "warnings": []
  },
  "data": {
    "status": "approved",
    "api_key": "<個人 key：只在這一次回應出現>",
    "key_id": "fe64153b8114722b9e6cfee462c993ea49f4d7ce34c2fc42dde5acc4c493984b",
    "scopes": [
      "articles:read",
      "sources:read"
    ],
    "expires_at": "2027-02-12T04:00:00Z",
    "user": {
      "name": "範例使用者",
      "email": "<核准的人的公司 email>"
    }
  }
}
```

#### device_code 的格式不對

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings/poll" -H 'Content-Type: application/json' -d '{"device_code": "not-a-device-code"}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "device_code 的格式不對",
    "hint": "把開始配對時回的 device_code 原樣帶回；它屬於這個環境，以 nrd_ 開頭",
    "retryable": false,
    "field": "device_code",
    "request_id": "req_cc60af8b4a7515640520656fa8f3e833"
  }
}
```

#### 使用者拒絕了配對

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 403

```json
{
  "error": {
    "code": "access_denied",
    "message": "使用者拒絕了這次配對",
    "hint": "不要自動重試：先問使用者要不要再試一次，要的話重新 POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_786bf592c64b270775b68f14a99600c7"
  }
}
```

#### device_code 不存在、已過期或已經用過

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 404

```json
{
  "error": {
    "code": "expired_token",
    "message": "device_code 不存在、已過期或已經用過",
    "hint": "重新 POST /v1/auth/pairings，把新的 user_code 給使用者",
    "retryable": false,
    "field": null,
    "request_id": "req_8cde156663db1e6ce301816e521b4a97"
  }
}
```

#### 這個帳號已有 10 把有效的個人 key

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 409

```json
{
  "error": {
    "code": "key_limit_reached",
    "message": "這個帳號已有 10 把有效的個人 key",
    "hint": "請使用者撤銷用不到的 key（DELETE /v1/auth/keys/{key_id}）；撤銷之後再重新 POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_e221296623f5997dda9bec61fc370fe4"
  }
}
```

#### 輪詢得比 interval 快

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

回應：HTTP 429

```json
{
  "error": {
    "code": "slow_down",
    "message": "輪詢得比 interval 快",
    "hint": "5 秒後再送（見 Retry-After），之後每次輪詢的間隔加 5 秒",
    "retryable": true,
    "field": null,
    "request_id": "req_66289411ad57809eec18e0c978b24543"
  }
}
```

### 可能的錯誤

- `400`：請求不合法：參數、cursor 或時間範圍有問題；error.hint 說明怎麼修正。
- `403`：使用者在瀏覽器拒絕了這次配對（access_denied）。
- `404`：device_code 不存在、已過期或已經用過（expired_token）。
- `409`：這個帳號已有 10 把有效的個人 key（key_limit_reached）。
- `429`：輪詢得比 interval 快（slow_down），或這個執行個體太忙；依 Retry-After 等待後再送。
- `500`：服務端的錯誤；回報問題時附上 request_id。
- `503`：個人登入沒有開啟，或 key 的儲存暫時無法使用；稍後再送。

每個 `code` 的意思、能不能重試與怎麼修，見錯誤頁（`/docs/reference/errors.md`）。

## GET /v1/auth/whoami：這把 key 是誰的

需要 key，不需要特定的 scope。

任何一種 key 都可以呼叫，不需要 scope：回這把 key 是 team key 還是個人 key、它的 principal、scope 與到期。

### 回應

成功時回 200。

型別 `WhoamiResponse`：whoami 的回應。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `meta` | `<Meta>` | 這次請求的資訊。 |
| `data` | `<Whoami>` | 這把 key 的資料。 |

已在本頁前面列出的型別：`Meta`。

### Whoami

這把 key 是誰的。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `kind` | `enum(team, user)` | team：給一個服務的 key。user：某個人透過配對取得的個人 key。 |
| `principal` | `string` | 限流與紀錄用的名稱：team key 是它的名稱，個人 key 是 `user:` 加上使用者 id。 |
| `scopes` | `array<string>` | 這把 key 的 scope。 |
| `expires_at` | `string｜null` | 到期：team key 是最後有效的一天（日期），個人 key 是到期的時間（UTC）。 |

### 範例

#### 這把 team key 是誰的

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/whoami"
```

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_cbf2e70283f2e57676dbde8d148376fb",
    "took_ms": 12,
    "warnings": []
  },
  "data": {
    "kind": "team",
    "principal": "reader",
    "scopes": [
      "articles:read"
    ],
    "expires_at": "2027-01-01"
  }
}
```

#### 這把個人 key 是誰的

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/whoami"
```

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_853524b916f1d7765a5a6ce673e58a0e",
    "took_ms": 12,
    "warnings": []
  },
  "data": {
    "kind": "user",
    "principal": "user:user_example",
    "scopes": [
      "articles:read",
      "sources:read"
    ],
    "expires_at": "2027-02-09T04:00:00Z"
  }
}
```

#### 沒帶 key

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/whoami"
```

回應：HTTP 401

```json
{
  "error": {
    "code": "unauthenticated",
    "message": "缺少 API key",
    "hint": "以 header `Authorization: Bearer <key>` 帶上這個環境的 key；沒有 key 的話，以配對取得個人 key：執行 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth login)`，再到它印出的網址以公司帳號登入、核對代碼後允許；給服務與 CI 用的 team key 向 TVBS AI 部門申請；說明見 /llms.txt（不需要 key）",
    "retryable": false,
    "field": null,
    "request_id": "req_8e207dd720dde336a4a18953255df6f1"
  }
}
```

### 可能的錯誤

- `400`：請求不合法：參數、cursor 或時間範圍有問題；error.hint 說明怎麼修正。
- `401`：沒帶 key，或 key 無效、過期。
- `429`：超過每分鐘的次數；依 Retry-After 等待後再送。
- `500`：服務端的錯誤；回報問題時附上 request_id。
- `503`：搜尋後端暫時無法使用；稍後再送。
- `504`：查詢逾時；稍後再送，或縮小時間範圍。

每個 `code` 的意思、能不能重試與怎麼修，見錯誤頁（`/docs/reference/errors.md`）。

## GET /v1/auth/keys：列出自己的 key

需要 key，不需要特定的 scope。

只給個人 key（team key 回 403）。回你名下有效的個人 key，不含 key 本身；`current` 標出這次請求用的那一把。

### 回應

成功時回 200。

型別 `KeysResponse`：自己名下有效的個人 key。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `meta` | `<Meta>` | 這次請求的資訊。 |
| `data` | `array<KeyListing>` | 新到舊；沒有有效的 key 時是空清單。 |

已在本頁前面列出的型別：`Meta`。

### KeyListing

一把個人 key 的資料，不含 key 本身。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `key_id` | `string` | key 的 id（64 個小寫 16 進位字元）。 |
| `client_name` | `string｜null` | 配對時 agent 自報的名稱。 |
| `scopes` | `array<string>` | 這把 key 的 scope。 |
| `created_at` | `string` | 建立時間（UTC）。 |
| `expires_at` | `string` | 到期時間（UTC）。 |
| `last_used_at` | `string｜null` | 最後使用時間（UTC，最多每小時更新一次）；沒用過是 null。 |
| `current` | `boolean` | true：這次請求用的就是這一把。 |

### 範例

#### 列出自己的 key

這個端點只給個人 key，指令要用個人 key 送：用 team key 照著執行會回 403 `permission_denied`。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys"
```

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_c4c310144f9a5351065f6b8d2e01c3c1",
    "took_ms": 12,
    "warnings": []
  },
  "data": [
    {
      "key_id": "d28dde58f5bd4a6b521fc32d7d24a28bfce92d3431e6305edae441bbbaa185a8",
      "client_name": "claude-code",
      "scopes": [
        "articles:read",
        "sources:read"
      ],
      "created_at": "2026-11-11T04:00:00Z",
      "expires_at": "2027-02-09T04:00:00Z",
      "last_used_at": "2026-11-14T03:40:00Z",
      "current": true
    },
    {
      "key_id": "d60589403e4f75c2562d6974c089733b435db42ddfc0252812eb8b13a9afc495",
      "client_name": "my-script",
      "scopes": [
        "articles:read",
        "sources:read"
      ],
      "created_at": "2026-11-11T04:00:00Z",
      "expires_at": "2027-02-09T04:00:00Z",
      "last_used_at": null,
      "current": false
    }
  ]
}
```

#### team key 不屬於任何一個人

這個請求是用缺少那個 scope 的 key 送的，照著執行得到什麼取決於你的 key（有那個 scope 時通常回 200，沒有時就是這個 403）。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys"
```

回應：HTTP 403

```json
{
  "error": {
    "code": "permission_denied",
    "message": "這個端點只給個人 key",
    "hint": "team key 不屬於任何一個人，沒有自己的 key 可以列出或撤銷；用個人的名義呼叫要先配對：POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_39ff675043d0a85e46642df0c8ff824f"
  }
}
```

### 可能的錯誤

- `400`：請求不合法：參數、cursor 或時間範圍有問題；error.hint 說明怎麼修正。
- `401`：沒帶 key，或 key 無效、過期。
- `403`：這把 key 沒有權限，或它是 team key：這個端點只給個人 key。
- `429`：超過每分鐘的次數；依 Retry-After 等待後再送。
- `500`：服務端的錯誤；回報問題時附上 request_id。
- `503`：搜尋後端暫時無法使用；稍後再送。
- `504`：查詢逾時；稍後再送，或縮小時間範圍。

每個 `code` 的意思、能不能重試與怎麼修，見錯誤頁（`/docs/reference/errors.md`）。

## DELETE /v1/auth/keys/{key_id}：撤銷自己的一把 key

需要 key，不需要特定的 scope。

只給個人 key。撤銷你名下的一把（可以是正在用的這一把，之後它立刻不能用）；已經撤銷的再撤銷一次也是成功。別人的 key 與不存在的 key 一樣回 404。

### 參數

| 名稱 | 位置 | 型別 | 必填 | 預設 | 說明 |
|---|---|---|---|---|---|
| `key_id` | path | `string` | 是 |  | GET /v1/auth/keys 回的 key_id。 |

### 回應

成功時回 200。

型別 `RevokeResponse`：撤銷一把 key 的回應。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `meta` | `<Meta>` | 這次請求的資訊。 |
| `data` | `<Revoked>` | 撤銷的結果；這把 key 已經是撤銷的狀態時也一樣。 |

已在本頁前面列出的型別：`Meta`。

### Revoked

撤銷的結果。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `key_id` | `string` | 被撤銷的 key 的 id。 |
| `status` | `enum(revoked)` | 固定是 revoked。 |

### 範例

#### 撤銷自己的一把 key

指令用到範例虛構的文章或來源，真的資料裡沒有它們，所以回應的內容不同，狀態碼也可能不同。在真的資料上照著執行回 404 `not_found`。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys/d60589403e4f75c2562d6974c089733b435db42ddfc0252812eb8b13a9afc495" -X DELETE
```

回應：HTTP 200

```json
{
  "meta": {
    "request_id": "req_659d41caeed94f85cb09ef38d0cea339",
    "took_ms": 12,
    "warnings": []
  },
  "data": {
    "key_id": "d60589403e4f75c2562d6974c089733b435db42ddfc0252812eb8b13a9afc495",
    "status": "revoked"
  }
}
```

#### team key 不屬於任何一個人

這個請求是用缺少那個 scope 的 key 送的，照著執行得到什麼取決於你的 key（有那個 scope 時通常回 200，沒有時就是這個 403）。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys/0000000000000000000000000000000000000000000000000000000000000000" -X DELETE
```

回應：HTTP 403

```json
{
  "error": {
    "code": "permission_denied",
    "message": "這個端點只給個人 key",
    "hint": "team key 不屬於任何一個人，沒有自己的 key 可以列出或撤銷；用個人的名義呼叫要先配對：POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_ab2e91629485a74fb4e53c9b02bbdfe6"
  }
}
```

#### 沒有這把 key，或它不是你的

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys/0000000000000000000000000000000000000000000000000000000000000000" -X DELETE
```

回應：HTTP 404

```json
{
  "error": {
    "code": "not_found",
    "message": "沒有這把 key",
    "hint": "用 GET /v1/auth/keys 列出你的 key，取其中的 key_id",
    "retryable": false,
    "field": null,
    "request_id": "req_7b32a8fa47b8ba4084bddc39c6b3e1a3"
  }
}
```

### 可能的錯誤

- `400`：請求不合法：參數、cursor 或時間範圍有問題；error.hint 說明怎麼修正。
- `401`：沒帶 key，或 key 無效、過期。
- `403`：這把 key 沒有權限，或它是 team key：這個端點只給個人 key。
- `404`：沒有這把 key，或它不是你的。
- `429`：超過每分鐘的次數；依 Retry-After 等待後再送。
- `500`：服務端的錯誤；回報問題時附上 request_id。
- `503`：搜尋後端暫時無法使用；稍後再送。
- `504`：查詢逾時；稍後再送，或縮小時間範圍。

每個 `code` 的意思、能不能重試與怎麼修，見錯誤頁（`/docs/reference/errors.md`）。
