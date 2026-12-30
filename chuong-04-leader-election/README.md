# Bài tập Chương 4: Distributed Leader Election Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 4)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go (Multithreaded Sockets)
- **Yêu cầu:** 5 socket processes (P1..P5) implementing Bully or Ring election with coordinator crash injection (P5 terminated).
- **Sản phẩm:** Executable simulator code, console election trace log, 2-page architectural design report.

Yêu cầu chi tiết trong slide bài giảng:

1. Spawn 5 process instances P1..P5 communicating over sockets.
2. Implement Bully Algorithm OR Ring Election Protocol.
3. Simulate coordinator crash by terminating active leader P5.
4. Confirm remaining nodes detect timeout and elect new leader P4.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| Election Protocol Logic: Correct Bully Algorithm or Ring Election message state machine | 40% | Lớp `Node` trong `bully_election.py` |
| Automated Failure Detection: Timeout detection upon coordinator P5 crash and automatic re-election of P4 | 30% | `Node._failure_detector`, kịch bản 1 |
| Execution Trace Output: Clear console trace showing ELECTION, OK, and COORDINATOR messages | 20% | [execution_trace.log](execution_trace.log) |
| Design Report: 2-page architectural design report covering message complexity and edge cases | 10% | [DESIGN_REPORT.pdf](DESIGN_REPORT.pdf) (2 trang), [bản Markdown](DESIGN_REPORT.md) |

## Kiến trúc

Bài chọn thuật toán **Bully**. Mỗi nút là một process riêng, trao đổi JSON qua TCP.

```mermaid
sequenceDiagram
    participant P1
    participant P2
    participant P3
    participant P4
    participant P5
    Note over P5: Bị kill
    Note over P2: Hết thời gian chờ heartbeat
    P2->>P3: ELECTION
    P3-->>P2: OK
    P2->>P4: ELECTION
    P4-->>P2: OK
    P2-xP5: ELECTION
    P4-xP5: ELECTION
    Note over P4: Không ai cao hơn trả lời
    P4->>P1: COORDINATOR
    P4->>P2: COORDINATOR
    P4->>P3: COORDINATOR
```

| Kịch bản | Chứng minh |
|---|---|
| 1 | P5 sập, các nút tự phát hiện và bầu P4 |
| 2 | P4 sập tiếp, P3 lên thay |
| 3 | P5 khởi động lại và giành lại vai trò leader |

## Cài đặt

Cần Python 3.10 trở lên, không cần cài thêm thư viện. Trên Windows thay `python3` bằng `python`.

## Cách chạy

Chạy từ thư mục gốc của repo:

```bash
cd chuong-04-leader-election
python3 run_demo.py --output execution_trace.log
python3 -m unittest -v
```

Demo chạy khoảng 4 giây và tự dừng mọi process. Thứ tự một số dòng trace có thể khác giữa các lần chạy vì 5 process chạy song song.

## Ảnh chụp màn hình

**Chạy demo**

![Chạy demo](images/terminal.png)

**Chạy kiểm thử**

![Chạy kiểm thử](images/tests.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `bully_election.py` | Giao thức Bully, process nút và lớp quản lý cụm |
| `run_demo.py` | 3 kịch bản có kiểm tra kết quả |
| `test_bully_election.py` | Kiểm thử tự động |
| `DESIGN_REPORT.md, DESIGN_REPORT.pdf` | Báo cáo thiết kế 2 trang |
| `execution_trace.log` | Kết quả chạy |
