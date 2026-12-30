# Bài tập Chương 10: Secure Group Multicast & ABAC Policy Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 10)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go (Sockets + AES-GCM)
- **Yêu cầu:** Key Controller managing LKH binary tree across 8 multicast clients (O(log N) Join/Leave), AES-256-GCM, and ABAC engine.
- **Sản phẩm:** Key Server & client code, forward/backward secrecy verification trace, design report.

Yêu cầu chi tiết trong slide bài giảng:

1. LKH Rekey Message Format: Header with MSG_TYPE (JOIN/LEAVE), REKEY_NODE_ID; Payload is an encrypted array of {Node_ID, New_KEK} blocks encrypted under child keys.
2. Clients parse message, locate block matching held child key, and decrypt new path KEKs.
3. Policy Engine checks client attributes before dispatching multicast message.
4. Rule: ALLOW IF Client.Role == 'Publisher' AND Time >= 08:00 AND Time <= 18:00.
5. Verify departing members cannot decrypt new multicast messages.
6. Verify new joining members cannot decrypt past recorded messages.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| LKH Binary Tree & Rekeying Logic: Implements O(log N) Join (Forward Secrecy) and Leave (Backward Secrecy) rekeying | 35% | `Controller`, `recover` trong `secure_group.py` |
| AES Multicast Encryption & Decryption: Encrypts multicast payloads using AES-256-GCM with active root group key | 30% | `seal`, `open_box`, `MemberState` |
| ABAC Policy Engine Evaluation: Enforces Subject, Action, and Time attributes before dispatching messages | 25% | `allowed` |
| Code Structure & Design Report: Clean socket/tree implementation and verification checklist report | 10% | [DESIGN_REPORT.md](DESIGN_REPORT.md) |

## Kiến trúc

```mermaid
flowchart TD
    N1["1: khóa gốc"] --> N2["2"] & N3["3"]
    N2 --> N4["4"] & N5["5"]
    N3 --> N6["6"] & N7["7"]
    N4 --> C0["Client 0"] & C1["Client 1"]
    N5 --> C2["Client 2"] & C3["Client 3"]
    N6 --> C4["Client 4"] & C5["Client 5"]
    N7 --> C6["Client 6"] & C7["Client 7"]
```

Key Server và 8 client là 9 process riêng. Mỗi client giữ 4 khóa trên đường từ lá lên gốc. Khi client 7 rời nhóm, server chỉ gửi 5 khối đổi khóa. Demo thử giải mã trực tiếp để chứng minh người mới không đọc được dữ liệu cũ và người đã rời không đọc được dữ liệu mới.

## Cài đặt

Cần Python 3.10 trở lên và thư viện `cryptography`. Chạy từ thư mục gốc của repo:

```bash
cd chuong-10-secure-multicast
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Trên Windows, thay `python3` bằng `python` và kích hoạt bằng `.venv\Scripts\activate`.

## Cách chạy

Trong cùng thư mục, khi môi trường ảo đang bật:

```bash
python3 run_demo.py
python3 -m unittest -v
```

Demo tự ghi `execution_trace.log`. Giờ của server trong demo được cố định là 12:00 để luật thời gian cho kết quả giống nhau mỗi lần chạy.

## Ảnh chụp màn hình

**Chạy demo**

![Chạy demo](images/terminal.png)

**Chạy kiểm thử**

![Chạy kiểm thử](images/tests.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `secure_group.py` | Cây LKH, AES-GCM, ABAC, server và client |
| `run_demo.py` | Demo 9 process có kiểm tra kết quả |
| `test_secure_group.py` | Kiểm thử tự động |
| `DESIGN_REPORT.md` | Báo cáo thiết kế |
| `requirements.txt` | Thư viện cần cài |
| `execution_trace.log` | Kết quả chạy |
