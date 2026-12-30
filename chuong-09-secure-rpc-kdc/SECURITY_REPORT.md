# Báo cáo bảo mật: Secure RPC và KDC

## 1. Mô hình

Có 3 process trao đổi qua TCP: KDC, client Alice và server Bob. Kẻ tấn công có thể nghe lén, sửa, chèn và phát lại gói tin. KDC được tin cậy. Alice và KDC có chung khóa `K_A`, Bob và KDC có chung khóa `K_B`.

Demo sinh hai khóa dài hạn lúc khởi động và phát cho từng process. Đây là giả định cấp khóa an toàn ban đầu.

## 2. Bắt tay Needham-Schroeder

`E_K(x)` là mã hóa AES-256-CBC kèm HMAC-SHA256 bằng các khóa con suy ra từ `K`.

| Bước | Thông điệp | Kiểm tra |
|---|---|---|
| 1 | Alice → KDC: `Alice, Bob, R_A` | `R_A` ngẫu nhiên 128 bit |
| 2 | KDC → Alice: `E_KA(R_A, Bob, K_AB, ticket)` | Alice so `R_A`, tên và thời hạn |
| 3 | Alice → Bob: `ticket`, `E_KAB(nonce, session_id)` | Bob mở `ticket = E_KB(Alice, K_AB, ...)` |
| 4 | Bob → Alice: `E_KAB(R_B, nonce)` | Alice so nonce của mình |
| 5 | Alice → Bob: `E_KAB(R_B - 1)` | Bob xác nhận Alice có `K_AB` |

So với giao thức gốc, bài có thêm hai điểm:

- **Vé có hạn 120 giây và chỉ dùng một lần.** Giao thức gốc bị tấn công Denning-Sacco: kẻ có `K_AB` cũ có thể phát lại vé cũ. Thời hạn thu hẹp cửa sổ tấn công này.
- **Bob gửi xác nhận cuối** để Alice biết kênh đã sẵn sàng trước khi gửi RPC.

## 3. Bảo vệ kênh RPC

1. HKDF-SHA256 tạo khóa AES và khóa HMAC riêng cho từng loại thông điệp và từng chiều. Gói của chiều này không dùng được cho chiều kia.
2. Mỗi gói dùng IV ngẫu nhiên 16 byte mới, đệm PKCS7, mã hóa AES-256-CBC.
3. HMAC-SHA256 tính trên cả IV và bản mã (Encrypt-then-MAC).
4. Bên nhận so HMAC bằng `hmac.compare_digest` trước khi giải mã. Gói bị sửa không tới được bước gỡ đệm, nên không lộ thông tin kiểu padding oracle.

## 4. Chống phát lại

Mỗi yêu cầu có nonce ngẫu nhiên 128 bit nằm trong phần mã hóa. Server lưu các nonce đã dùng trong phiên và trả `REPLAY_DETECTED` khi gặp lại. Trả lời mang cùng nonce để client ghép đúng yêu cầu.

## 5. Kết quả kiểm chứng

| Tấn công | Kết quả trong demo |
|---|---|
| Gọi RPC khi chưa xác thực | `AUTH_FAILED` |
| Gửi lại nguyên gói ghi | `REPLAY_DETECTED` |
| Lật một bit bản mã | `AUTH_FAILED` |
| Đọc lại dữ liệu sau các tấn công | `Balance` vẫn là 500 |

`test_secure_rpc.py` có thêm kiểm thử cho mã hóa, vé, xác thực và chạy TCP thật.

## 6. Giới hạn

- KDC là điểm lỗi đơn. KDC bị chiếm thì mọi khóa phiên bị lộ.
- Không có forward secrecy: lộ `K_A` hoặc `K_B` thì giải mã được phiên cũ đã ghi lại.
- Thời hạn vé cần đồng hồ các máy gần khớp nhau.
- Nonce, vé đã dùng và dữ liệu chỉ nằm trong RAM. Server xử lý lần lượt từng kết nối.
