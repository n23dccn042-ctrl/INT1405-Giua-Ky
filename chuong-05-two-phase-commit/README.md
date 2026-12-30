# Bài tập Chương 5: Two-Phase Commit (2PC) Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 5)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go (Sockets + WAL)
- **Yêu cầu:** 1 Coordinator + 3 Participant socket servers with synchronous Write-Ahead Logging (WAL) and abort/reboot recovery.
- **Sản phẩm:** Coordinator & participant code, WAL log files, failure injection trace, design report.

Yêu cầu chi tiết trong slide bài giảng:

1. Architecture: 1 Coordinator socket server + 3 Participant socket servers.
2. Stable Storage: Synchronously append state changes to local WAL log files.
3. Failure Injection: Simulate a Participant voting ABORT and reboot log recovery.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| 2PC Protocol & State Machines: Correct VOTE_REQUEST, GLOBAL_COMMIT, and GLOBAL_ABORT state transitions | 40% | `Coordinator`, `Participant` trong `two_phase_commit.py` |
| Stable Storage Write-Ahead Logging: Synchronous append of state transitions to local WAL files before sending | 30% | `WriteAheadLog`, các tệp trong [wal](wal/) |
| Failure Injection & Log Recovery Test: Simulates participant VOTE_ABORT and crash/reboot WAL recovery | 20% | Kịch bản 2, 3 và 4 |
| Design Report & Documentation: Well-structured documentation explaining blocking limits and recovery | 10% | [DESIGN_REPORT.md](DESIGN_REPORT.md) |

## Kiến trúc

Coordinator và 3 participant là 4 process riêng, mỗi process có TCP server và tệp WAL của mình.

```mermaid
flowchart LR
    C["Client"] -->|EXECUTE| K["Coordinator<br/>coordinator.wal"]
    K <-->|VOTE / GLOBAL / ACK| P1["P1<br/>P1.wal"]
    K <-->|VOTE / GLOBAL / ACK| P2["P2<br/>P2.wal"]
    K <-->|VOTE / GLOBAL / ACK| P3["P3<br/>P3.wal"]
```

| Kịch bản | Chứng minh |
|---|---|
| 1 | Cả ba nút đồng ý, giao dịch 101 commit |
| 2 | P3 từ chối, giao dịch 102 abort; P3 bị kill rồi khôi phục từ WAL |
| 3 | P2 sập khi đang READY, khởi động lại và hỏi coordinator để commit |
| 4 | Coordinator sập trước khi quyết định, cả ba nút bị blocking cho đến khi nó khởi động lại |

## Cài đặt

Cần Python 3.10 trở lên, không cần cài thêm thư viện. Trên Windows thay `python3` bằng `python`.

## Cách chạy

Chạy từ thư mục gốc của repo:

```bash
cd chuong-05-two-phase-commit
python3 run_demo.py --output execution_trace.log
python3 -m unittest -v
```

Mỗi lần chạy, demo tạo lại 4 tệp trong thư mục `wal/`.

## Ảnh chụp màn hình

**Chạy demo**

![Chạy demo](images/terminal.png)

**Chạy kiểm thử**

![Chạy kiểm thử](images/tests.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `two_phase_commit.py` | WAL, máy trạng thái và TCP server |
| `cluster.py` | Tạo process, gây lỗi và khởi động lại |
| `run_demo.py` | 4 kịch bản có kiểm tra kết quả |
| `test_two_phase_commit.py` | Kiểm thử tự động |
| `wal/` | WAL của lần chạy đã lưu |
| `DESIGN_REPORT.md` | Báo cáo thiết kế |
| `execution_trace.log` | Kết quả chạy |
