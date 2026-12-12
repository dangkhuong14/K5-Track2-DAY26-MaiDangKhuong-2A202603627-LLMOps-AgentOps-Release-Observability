# Báo cáo cá nhân · Day26 Release gate — MaiDangKhuong-2A202603627

> Mọi nhận định đều dẫn trực tiếp từ số liệu report JSON, audit log và trace trên Langfuse của MSSV `2A202603627`.

## 1. Thông tin

- Họ tên: Mai Đăng Khương
- MSSV (trùng `student.yaml`): 2A202603627
- Email: khuongmaidev@gmail.com
- Link repository: https://github.com/dangkhuong14/K5-Track2-DAY26-MaiDangKhuong-2A202603627-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-f22f72002f` (bộ chính 20 ticket), `ds-015d774ee8` (bộ `peak` 20 ticket)
- Hệ điều hành / Python: Windows 11 / Python 3.12.16 (`.venv`)

## 2. CP1 — Trace agent ADK

- Trace Example 1 (span tool `say_hello`):
  - `trace_id`: `e807e0cc6c606503f318676508c96e55`
  - Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/e807e0cc6c606503f318676508c96e55
- Trace Example 2 (`hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example=named-trace`):
  - `trace_id`: `d1902769e168778a3283da5a4298af68`
  - Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/d1902769e168778a3283da5a4298af68
- Trace Example 3 (`research-pipeline`, span riêng cho `researcher` và `writer` + token usage):
  - `trace_id`: `deacb8e5d1d1201a73bff1bfb9df7e43`
  - Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/deacb8e5d1d1201a73bff1bfb9df7e43
- Trace Example 4 (`adk-request`, score `user-feedback = 1`, `NUMERIC`, comment `"The answer was helpful."`):
  - `trace_id`: `ba6fb1e92aed8fdf9993bc670b0602ce`
  - Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/ba6fb1e92aed8fdf9993bc670b0602ce
- Vì sao Example 2 phải dùng `run_async()`:
  - `propagate_attributes(...)` gắn tên trace, tags và metadata vào **OpenTelemetry Context** (`contextvars`) của coroutine hiện tại.
  - Hàm đồng bộ `runner.run()` của Google ADK tạo một thread/event loop riêng bên trong nên **không kế thừa** OTel context từ thread gọi, khiến các thuộc tính trong `propagate_attributes` không đi vào span con (như Example 1 `e807e0cc6c606503f318676508c96e55` chỉ hiện tên mặc định `invocation [hello_app]`).
  - Khi dùng `runner.run_async()` trên cùng event loop bên trong `with propagate_attributes(...)`, OTel context được truyền xuyên suốt nên trace `d1902769e168778a3283da5a4298af68` nhận đầy đủ tên `hello-agent-request`, tags `["google-adk", "cookbook"]` và metadata `example=named-trace`.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a` (version label trên Langfuse: `v1-417e8368`)
- Trường nào nằm trong digest, trường nào không, vì sao:
  - Nằm trong digest (`PINNED_FIELDS`): `model`, `params`, `prompt`, `tools` — vì đây là các trường trực tiếp quyết định hành vi, chất lượng, latency và chi phí của trợ lý.
  - Không nằm trong digest: `name`, `description`, `commit_message` và các metadata mô tả khác — vì sửa mô tả hay ghi chú không làm đổi hành vi runtime, tránh tạo version giả.
- Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`, dataset `ds-f22f72002f`):
  - `n = 20`, `scored = 20`, `judge_coverage = 100.0%`
  - `score = 65.0%` (`category_acc = 90.0%`, `priority_acc = 40.0%`, `escalate_acc = 65.0%`)
  - `json_valid_rate = 95.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1084 ms`, `cost_per_item_usd = $0.000065`
- Field yếu nhất và 2 trace minh họa:
  - Field yếu nhất là **`priority`** (`40.0%`, sai 12/20 ticket), tiếp theo là `escalate` (`65.0%`).
  - Trace 1: `f8cedf009a91912cb05aa086b70424a3` — Ticket `T002` (đơn LX887507 sai số nhà, đang bị giữ ở kho): gold là `priority=P2`, nhưng v1 xuất `priority="P3"` (`category` và `escalate` đúng). Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/f8cedf009a91912cb05aa086b70424a3
  - Trace 2: `7c7b4c7f25df9fb9ae2702121001b63a` — Ticket `T012` (màn hình 27 inch đơn LX257122 bị ướt và hỏng mạch, trị giá 1.200k): gold là `priority=P1, escalate=True`, nhưng v1 xuất `priority="P3", escalate=false`. Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/7c7b4c7f25df9fb9ae2702121001b63a
- Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:
  - Khi sửa file `release/bundles/v1.yaml` và chạy `eval --label production`, CLI báo lỗi dừng ngay: digest mới tính từ file khác với `sha256:417e8368e80dc27a` đã lưu trong `release/registry.json`, yêu cầu hoàn tác thay đổi và tạo bundle mới.
  - Cơ chế này đúng vì **version trong registry phải bất biến (immutable)**: đảm bảo khi rollback về `v1` hệ thống khôi phục chính xác 100% cấu hình đã từng được đánh giá và chạy trên production, không bị "trôi cấu hình" âm thầm.

## 4. CP3 — Eval gate

- Lần INCONCLUSIVE:
  - Lệnh:
    - `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json`
    - `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`
  - Kết quả: `GATE (gate-v1): INCONCLUSIVE` (exit code `2`), log tại `submission/evidence/cp3_gate_inconclusive.txt`.
  - Lý do: `candidate không đủ mẫu: n=10 < 15` (dù `score` trên 10 mẫu là `66.7%` cao hơn baseline `65.0%`).
- Lần thử với bundle `scratch/v1-temp.yaml` (đổi `temperature: 0.2 -> 1.2`, digest `sha256:b33975849fe06000`):
  - Lệnh:
    - `python src/run.py eval --bundle scratch/v1-temp.yaml` → `submission/reports/eval-v1-temp-b3397584.json`
    - `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b3397584.json`
  - Kết quả: `GATE (gate-v1): FAIL` (exit code `1`), log tại `submission/evidence/cp3_gate_temp.txt`.
  - Check hỏng: `json_valid_rate = 0.9000 < 0.95` và `score_drop = 0.1500 > 0.02` (`score` tụt từ `65.0%` xuống `50.0%`, `priority_acc` tụt từ `40.0%` xuống `15.0%`).
  - Check đạt: `tool_error_rate = 0.0000 <= 0.05`, `p95_latency_ratio = 1.0000 <= 1.3`, `cost_ratio = 1.0000 <= 2.0`.
- INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:
  - `FAIL` nghĩa là **đủ bằng chứng** để kết luận candidate vi phạm ít nhất một tiêu chí chất lượng/chi phí/độ trễ.
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng** (thiếu metric, cỡ mẫu `n < 15`, hoặc `judge_coverage < 0.9`). Không được coi là `PASS` vì mẫu quá nhỏ hoặc judge chấm thiếu sẽ che giấu regression (fail-closed: không đủ bằng chứng thì tạm dừng, không tự động promote).
- Vì sao `score_drop` so với baseline:
  - Nếu chỉ đặt một ngưỡng tuyệt đối (ví dụ `score >= 0.70`), một bản đang chạy tốt ở `88.3%` bị tụt mạnh xuống `73.3%` (mất 15 điểm %) vẫn vượt ngưỡng tuyệt đối và lọt lên production. So tương đối `baseline.score - candidate.score <= 0.02` giúp chặn mọi regression so với bản production hiện tại.

## 5. CP4 — Candidate và phát hành

- Bạn sửa gì trong `v2.yaml` (`sha256:543990f261e8b689`), nhắm vào điểm yếu nào ở CP2:
  - Giữ nguyên `model: logix-mini` và tool `lookup_order(order_id: string)`.
  - Giảm `temperature` từ `0.2` xuống `0.1` để phân loại ổn định hơn.
  - Bổ sung quy tắc rõ ràng cho từng mức `P1`, `P2`, `P3`, bổ sung quy tắc khi nào đặt `escalate = true`, và thêm 1 ví dụ minh họa định dạng JSON đầu ra — nhắm trực tiếp vào 2 field yếu nhất ở CP2 là `priority` (`40.0%`) và `escalate` (`65.0%`).
- Metric v1 → v2 (từ `submission/reports/rel-61278438cf-baseline.json` và `rel-61278438cf-candidate.json`):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:543990f261e8b689`) |
|---|---|---|
| score | 65.0% | 88.3% (+23.3%) |
| category / priority / escalate | 90.0% / 40.0% / 65.0% | 90.0% / 95.0% / 80.0% |
| p95 latency | 1084 ms | 1169 ms (+7.8%) |
| cost / item | $0.000065 | $0.000097 (+49.2%) |

- Đánh đổi cost/latency so với giới hạn trong policy (`gate-v1`):
  - Prompt dài hơn làm `p95_latency_ratio = 1.0782` (tăng 7.8%, nằm gọn dưới ngưỡng `<= 1.3`) và `cost_ratio = 1.4923` (tăng 49.2%, dưới ngưỡng `<= 2.0`). Đây là đánh đổi hợp lý để đổi lấy `priority` tăng từ `40.0% -> 95.0%` và `score` tăng `+23.3%`.
- Release `paused` (judge-timeout) và `promoted`:
  - `PAUSED`: `release_id = rel-b415bb214b` (`--judge-timeout 0.3`, `judge_coverage = 0.70 < 0.9` → `INCONCLUSIVE`, production giữ nguyên `v1`). Evidence: `submission/reports/rel-b415bb214b-baseline.json`, `submission/reports/rel-b415bb214b-candidate.json`, `submission/reports/rel-b415bb214b-gate.json`.
  - `PROMOTED`: `release_id = rel-61278438cf` (`PASS` cả 5/5 check, production chuyển sang `v2`). Evidence: `submission/reports/rel-61278438cf-baseline.json`, `submission/reports/rel-61278438cf-candidate.json`, `submission/reports/rel-61278438cf-gate.json`.
- Link PR có check `eval-gate` xanh:
  - https://github.com/dangkhuong14/K5-Track2-DAY26-MaiDangKhuong-2A202603627-LLMOps-AgentOps-Release-Observability/pull/1
- So sánh trace v1 và v2 trên cùng một ticket (`T002`, gold: `sai_dia_chi / P2 / escalate=false`):
  - v1 (`dc2782546cdfab37d9b3b1f14084d0c9`): xuất `priority="P3"` (sai). Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/dc2782546cdfab37d9b3b1f14084d0c9
  - v2 (`85dc893fec3e7334bead268b22dbaf50`): xuất `priority="P2"` (đúng cả 3 trường). Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/85dc893fec3e7334bead268b22dbaf50

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC, từ `release/audit_log.jsonl`):
  - `2026-12-12T08:59:37+00:00` — `rel-c3fe4e9106`: chạy release cho `v3-hotfix.yaml` (`sha256:c133f1dba31de30f`) → gate `FAIL` → `blocked` (production vẫn ở `v2`).
  - `2026-12-12T08:59:42+00:00` — `rel-069263f0a4`: Sales ép lên gấp, chạy `--override emergency-promotion-v1 --ticket INC-2601` → `override-promoted` (production lên `v3`).
  - `2026-12-12T08:59:45+00:00` — chạy `eval --label production` (`submission/reports/eval-v3-hotfix-c133f1db.json`) → phát hiện regression nặng trên production (`tool_error_rate = 100%`, `score` tụt từ `88.3%` xuống `73.3%`, `p95` vọt lên `2189 ms`).
  - `2026-12-12T08:59:48+00:00` — `rel-ed6f50365a`: thực hiện `rollback --to-version 2 --ticket INC-2601` → `rolled-back`, production quay về `v2`.
- **Thay đổi trong hotfix** (`python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`):
  - Commit message: `"Đồng bộ naming camelCase theo Order API v2"`
  - Trường pinned thay đổi: `['tools']`
  - Tham số của tool `lookup_order` bị đổi từ `{"order_id": "string"}` sang `{"orderId": "string"}`.
- **Nguyên nhân gốc và chuỗi bằng chứng**:
  - **Trường bị đổi**: `tools[0].parameters` đổi tên key từ `order_id` sang `orderId`, không khớp với backend yêu cầu tham số bắt buộc `order_id`.
  - **Biểu hiện trong trace** (lọc version `cand-c133f1db` / `v3-c133f1db`):
    - Trace 1 (`rel-c3fe4e9106-candidate`, ticket `T002`): `4219290b16921900283151dbdf7b51ce` — span tool `lookup_order` báo `ERROR: 400 Bad Request: missing required parameter 'order_id'`, latency tăng lên `2112.4 ms`, `priority` sai (`P3` thay vì `P2`). Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/4219290b16921900283151dbdf7b51ce
    - Trace 2 (`rel-c3fe4e9106-candidate`, ticket `T005`): `db23ea355338397db63853e4ca32e9f9` — span tool `lookup_order` báo `ERROR: 400 Bad Request: missing required parameter 'order_id'`, latency `2193.3 ms`, `priority` sai (`P3` thay vì `P2`). Link: https://jp.cloud.langfuse.com/project/cmwx9uhzm001zad0ews4u34v0/traces/db23ea355338397db63853e4ca32e9f9
    - Trace quan sát production sau override (`eval-v3-hotfix-c133f1db.json`): `d1084340e3e213f9ae0ea111e0a386a3` (`T002`) và `67fb2f4c1bfd03acd277af9ffec3011d` (`T005`) lặp lại y hệt lỗi `tool_error`.
  - **Check gate hỏng** (`submission/reports/rel-c3fe4e9106-gate.json`):
    - `tool_error_rate = 1.0000` vi phạm `<= 0.05` (100% lệnh gọi tool lỗi).
    - `score_drop = 0.1500` vi phạm `<= 0.02` (`score` tụt từ `88.3%` xuống `73.3%`, `priority_acc` tụt từ `95.0%` xuống `50.0%`).
    - `p95_latency_ratio = 1.8723` vi phạm `<= 1.3` (`1169 ms -> 2189 ms`).
- **Nếu policy chỉ có ngưỡng tuyệt đối**, lỗi này có bị bắt không?
  - Với chính lỗi `v3-hotfix` này: nếu chỉ đặt ngưỡng tuyệt đối trên `score` (ví dụ `score >= 0.70`) và `json_valid_rate >= 0.95` thì **không bắt được** vì `v3-hotfix` vẫn có `score = 73.3%` và `json_valid_rate = 95.0%`. Tuy nhiên, vì `policy.yaml` có ngưỡng tuyệt đối `tool_error_rate <= 0.05` (thực tế `1.0000`), riêng check tool error tuyệt đối vẫn bắt được; còn các regression về chất lượng (`score_drop = 0.15`) và độ trễ (`p95_latency_ratio = 1.8723`) chỉ được phát hiện rõ nhờ so tương đối với baseline `v2`.
- **Override**:
  - `override.name`: `emergency-promotion-v1`, `ticket`: `INC-2601`, `reason`: `"Sales yeu cau phat hanh khan trong dem du gate FAIL"`.
  - Kiểm soát override: chỉ cho phép các tên override định nghĩa sẵn trong `policy.yaml`, bắt buộc có `reason` + mã `ticket` sự cố, ghi đầy đủ vào `audit_log.jsonl`, yêu cầu người phê duyệt thứ hai (on-call lead) và tự động đặt thời hạn rà soát/rollback nếu metric online (như `tool_error_rate`) vượt ngưỡng.
- **Rollback**:
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Tool lookup_order loi 100% do doi tham so order_id thanh orderId gay tut priority va tang p95 latency" --ticket INC-2601`
  - Thời gian thực hiện: dưới 1 giây (chỉ cập nhật nhãn `production` từ `v3 -> v2` trong `release/registry.json`, mirror nhãn lên Langfuse và ghi 1 dòng audit `rel-ed6f50365a`).
  - Nhanh hơn rollback code vì không cần build image, chạy lại CI/CD hay redeploy server — bundle `v2` đã bất biến và lưu sẵn trong registry, chỉ cần dời alias `production`.
- **Phòng ngừa**:
  - Bật branch protection trên GitHub yêu cầu check `eval-gate` bắt buộc xanh mới cho merge.
  - Thêm bước contract test kiểm tra schema `tools` của bundle khớp với schema thật của backend `Order API` trước khi chạy eval.
  - Thiết lập auto-rollback khi canary/production ghi nhận `tool_error_rate > 5%` trong 5 phút đầu sau khi promote hoặc override.
- Link PR có check `eval-gate` đỏ:
  - https://github.com/dangkhuong14/K5-Track2-DAY26-MaiDangKhuong-2A202603627-LLMOps-AgentOps-Release-Observability/pull/2

## 7. Bonus

- **B1 — Canary** (`src/lab/canary.py`, `tests/test_my_canary.py`):
  - 2 test tự viết kiểm tra: (1) tăng tỉ lệ canary `5% -> 25% -> 50%` không làm đổi cohort của session đang mở có bucket nằm trong `[10, 20)` (sẽ fail nếu `assign` bốc thăm lại ở mỗi lượt), trong khi session mới vẫn đi canary; (2) gọi `abort()` đặt `aborted=True`, `canary_percent=0`, trả về danh sách session canary sắp xếp tăng dần để drain, giữ nguyên cohort cho session đang mở và định tuyến toàn bộ session mới về `stable`.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: nếu mỗi lượt tin nhắn đều so sánh lại `bucket(session_id) < canary_percent` thì khi tăng tỉ lệ canary từ `5%` lên `25%`, mọi ticket đang mở có `bucket` từ `5` đến `24` sẽ bị nhảy từ `stable` sang `canary` giữa chừng (đổi prompt/tool schema giữa hội thoại). Do đó bắt buộc phải lưu assignment cố định cho từng session ngay lượt đầu tiên.
- **B2 — Drift** (`src/lab/drift.py`, `submission/evidence/b2_drift.txt`, `submission/reports/eval-v2-peak-543990f2.json`):
  - `PSI = 1.4729` → mức cảnh báo **`drift`** (`> 0.2`), do phân phối category mùa cao điểm dịch chuyển rất mạnh: `giao_tre` tăng từ `30.0%` lên `57.5%`, `hang_hong` giảm từ `30.0%` xuống `5.0%`, `sai_dia_chi` giảm từ `35.0%` xuống `17.5%`, `hoan_tien` tăng `5.0% -> 10.0%`, `khac` tăng `0.0% -> 10.0%`.
  - Ảnh hưởng tới metric production dù bundle `v2` không đổi: trên bộ `peak` (`ds-015d774ee8`), `category_acc` giảm từ `90.0%` xuống `85.0%`, `escalate_acc` tăng từ `80.0%` lên `85.0%`, `p95_latency` thay đổi từ `1169 ms` xuống `1150 ms` (tổng `score` vẫn `88.3%`). Điều này cho thấy drift làm dịch chuyển từng chỉ số thành phần dù cấu hình không đổi.
  - Đề xuất ngưỡng cảnh báo tránh báo động giả: tính PSI trên cửa sổ trượt đủ lớn (tối thiểu `n >= 200` ticket hoặc 24 giờ), kết hợp điều kiện kéo dài nhiều cửa sổ liên tiếp: `PSI < 0.1` bình thường, `0.1 <= PSI <= 0.2` ghi nhận `watch` (không đánh thức on-call), chỉ bật cảnh báo `drift` khi `PSI > 0.2` liên tục 2 cửa sổ và kèm biến động metric chất lượng/tỉ lệ lỗi.

## 8. Khó khăn và cách xử lý

- Lỗi `401 UnauthorizedError` khi chạy CP1 kết nối Langfuse:
  - Nguyên nhân: `LANGFUSE_BASE_URL` mặc định trong `.env.example` là EU (`https://cloud.langfuse.com`) trong khi project Langfuse của mình được tạo ở region JP (`https://jp.cloud.langfuse.com`).
  - Cách xử lý: cập nhật `LANGFUSE_BASE_URL=https://jp.cloud.langfuse.com` trong `.env`, xác thực `auth_check()` thành công và chạy lại toàn bộ CP1–CP5 có trace đầy đủ.
- GitHub Actions chưa tự chạy trên PR đầu tiên do repo được fork:
  - Nguyên nhân: GitHub mặc định tắt workflow trên repo fork cho đến khi bật xác nhận ở tab Actions.
  - Cách xử lý: bật GitHub Actions trong tab Actions của repo để workflow `eval-gate` chạy trên PR.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md`:
  - C1 (Trace ADK): 10/10
  - C2 (Release unit & baseline): 15/15
  - C3 (Eval gate): 25/25
  - C4 (Candidate & phát hành): 20/20
  - C5 (Sự cố hotfix): 20/20
  - C6 (Báo cáo & nộp bài): 10/10
  - Bonus B1: 5/5, Bonus B2: 5/5
- Điều học được nhiều nhất:
  - Cách tách biệt **version bất biến (content digest)** khỏi **nhãn di động (`production`)** giúp biết chính xác production đang chạy gì và rollback trong dưới 1 giây.
  - Phân biệt rõ `INCONCLUSIVE` và `FAIL` trong eval gate, cũng như lý do phải so sánh tương đối với baseline để bắt regression thay vì chỉ dựa vào ngưỡng tuyệt đối.

## 10. Tài liệu tham khảo

- Slide và đề bài Day26 — LLMOps & AgentOps: Release gate & Observability.
- Langfuse Documentation — OpenTelemetry & Google ADK Integration (`https://langfuse.com/docs`).
- Google ADK Documentation — Agents, Tools & Workflow (`https://google.github.io/adk-docs/`).
