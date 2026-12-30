# Bài tập Chương 9: Secure RPC & KDC Authentication Proxy Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 9)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go (Sockets + Crypto)
- **Yêu cầu:** 3 socket processes (KDC Daemon, Client, Secure Server) using Needham-Schroeder tickets, AES-CBC, HMAC-SHA256, and Nonces.
- **Sản phẩm:** 3-process simulator code, encrypted/authenticated RPC trace log, security report.

Yêu cầu chi tiết trong slide bài giảng:

1. KDC Authentication: Implement Needham-Schroeder ticket granting sequence.
2. Secure RPC Channel: Encrypt RPC payloads using AES-CBC with session key K_AB.
3. Integrity Verification: Attach HMAC-SHA256 checksums to all RPC messages.
4. Anti-Replay Protection: Enforce nonce verification to detect and reject replayed RPC packets.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| KDC Handshake & Ticket Generation: Implements Needham-Schroeder ticket granting sequence and session key K_AB | 35% | `KDC`, `ResourceServer`, `Client` trong `secure_rpc.py` |
| AES Encryption & HMAC Channel Security: Encrypts RPC payloads with AES-CBC and attaches HMAC-SHA256 integrity tags | 30% | `seal`, `unseal` |
| Nonce Replay Mitigation: Enforces nonce verification to detect and reject replayed RPC packets | 25% | `Session.execute` |
| Documentation & Code Structure: Clean modular cryptographic code and security design report | 10% | [SECURITY_REPORT.md](SECURITY_REPORT.md) |

## Kiến trúc

```mermaid
sequenceDiagram
    participant A as Client (Alice)
    participant K as KDC
    participant B as Server (Bob)
    A->>K: Alice, Bob, R_A
    K-->>A: E_KA(R_A, Bob, K_AB, ticket)
    A->>B: ticket, E_KAB(nonce)
    B-->>A: E_KAB(R_B, nonce)
    A->>B: E_KAB(R_B - 1)
    B-->>A: E_KAB(ready)
    A->>B: RPC: AES-CBC + HMAC + nonce
```

Demo thử cả các tấn công: gọi khi chưa xác thực, gửi lại gói cũ và sửa bản mã. Server từ chối tất cả và dữ liệu không đổi.

## Cài đặt

Cần Python 3.10 trở lên và thư viện `cryptography`. Chạy từ thư mục gốc của repo:

```bash
cd chuong-09-secure-rpc-kdc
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

Để lưu lại trace: `python3 run_demo.py > execution_trace.log`.

## Ảnh chụp màn hình

**Chạy demo**

![Chạy demo](images/terminal.png)

**Chạy kiểm thử**

![Chạy kiểm thử](images/tests.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `secure_rpc.py` | Mã hóa, KDC, server, client và giao thức TCP |
| `run_demo.py` | Demo 3 process có kiểm tra kết quả |
| `test_secure_rpc.py` | Kiểm thử tự động |
| `SECURITY_REPORT.md` | Báo cáo bảo mật |
| `requirements.txt` | Thư viện cần cài |
| `execution_trace.log` | Kết quả chạy |
