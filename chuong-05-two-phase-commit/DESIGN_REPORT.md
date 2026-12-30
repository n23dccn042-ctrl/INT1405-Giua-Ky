# Báo cáo thiết kế: Mô phỏng Two-Phase Commit

## 1. Kiến trúc

Hệ thống có 4 process riêng: 1 coordinator và 3 participant (P1, P2, P3). Mỗi process là một TCP server và có tệp WAL riêng. Mỗi kết nối chở một yêu cầu và một trả lời, định dạng JSON trên một dòng. Client gửi `EXECUTE` tới coordinator để chạy giao dịch.

| Tệp | Vai trò |
|---|---|
| `two_phase_commit.py` | WAL, máy trạng thái participant và coordinator, TCP server |
| `cluster.py` | Tạo process, gây lỗi, khởi động lại, gom trace |
| `run_demo.py` | 4 kịch bản có kiểm tra kết quả |

## 2. Giao thức và trạng thái

**Pha 1 (bỏ phiếu).** Coordinator ghi `START_2PC`, gửi `VOTE_REQUEST`. Participant ghi phiếu vào WAL rồi mới trả lời.

**Pha 2 (quyết định).** Nếu mọi phiếu là `VOTE_COMMIT` thì coordinator ghi `GLOBAL_COMMIT`. Có một phiếu abort, hết thời gian chờ hoặc trả lời sai thì ghi `GLOBAL_ABORT`. Quyết định được ghi vào WAL trước khi gửi đi.

```mermaid
stateDiagram-v2
    [*] --> READY: VOTE_REQUEST / ghi VOTE_COMMIT
    [*] --> ABORT: VOTE_REQUEST, xung đột khóa / ghi VOTE_ABORT
    READY --> COMMIT: GLOBAL_COMMIT / ghi rồi trả ACK
    READY --> ABORT: GLOBAL_ABORT / ghi rồi trả ACK
```

Thông điệp lặp lại không làm đổi kết quả. Quyết định trái với trạng thái cuối bị từ chối bằng `ERROR`.

## 3. Write-ahead log

Mỗi dòng WAL là một JSON gồm `timestamp`, `node_id`, `tx_id`, `state`, `details`. Hàm `WriteAheadLog.append` ghi, `flush` rồi gọi `os.fsync` trước khi hàm trả về. Vì vậy trạng thái luôn được ghi trước khi thông điệp tương ứng được gửi.

Khi đọc lại, dòng cuối bị ghi dở sẽ được bỏ qua, và được cắt đi trước lần ghi kế tiếp. Hỏng ở giữa tệp thì báo lỗi, không đoán.

## 4. Sự cố và phục hồi

| Sự cố | Trạng thái trong WAL | Cách phục hồi | Kịch bản |
|---|---|---|---|
| Participant từ chối | `VOTE_ABORT` | Mọi nút rollback | 2 |
| Participant bị kill sau khi giao dịch xong | Quyết định cuối | Đọc WAL, khôi phục COMMIT hoặc ABORT | 2 |
| Participant sập khi đang READY | `VOTE_COMMIT` | Khởi động lại, gửi `DECISION_REQUEST` hỏi coordinator | 3 |
| Coordinator sập trước khi quyết định | `START_2PC` | Khởi động lại, ghi `GLOBAL_ABORT` và gửi cho mọi nút | 4 |

Coordinator được phép abort trong trường hợp cuối vì `GLOBAL_COMMIT` luôn được ghi trước khi gửi. WAL chưa có quyết định nghĩa là chưa participant nào nhận được lệnh commit.

## 5. Giới hạn blocking của 2PC

Participant đã bỏ phiếu `VOTE_COMMIT` không được tự quyết:

- Tự commit thì sai nếu nút khác đã bỏ phiếu abort.
- Tự abort thì sai nếu coordinator đã ghi commit và một nút khác đã thực hiện.

Vì vậy khi coordinator sập, participant phải giữ khóa và chờ. Kịch bản 4 cho thấy cả P1, P2, P3 kẹt ở READY cho đến khi coordinator khởi động lại. Nếu coordinator không trở lại, giao dịch kẹt vô thời hạn.

Three-Phase Commit giảm blocking nhưng cần giả định mạng không bị chia cắt. Hệ thống thực tế thường nhân bản coordinator bằng Raft hoặc Paxos.

## 6. Giới hạn của mô phỏng

- Giao dịch chỉ đổi trạng thái giao thức, không cập nhật cơ sở dữ liệu thật. Xung đột khóa của P3 được cấu hình sẵn cho Tx 102.
- Coordinator không tự gửi lại quyết định cho nút thiếu ACK. Nút đó hỏi lại khi khởi động.
- Kill process kiểm tra được phục hồi sau khi process chết, không mô phỏng mất điện của ổ đĩa.
