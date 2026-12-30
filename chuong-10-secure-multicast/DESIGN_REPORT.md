# Báo cáo thiết kế: Secure Group Multicast và ABAC

## 1. Kiến trúc

Key Server là một process, 8 client là 8 process riêng, trao đổi qua TCP. Key Server giữ cây khóa LKH, xác thực client, kiểm tra quyền ABAC và phân phối thông điệp.

| Thành phần trong `secure_group.py` | Vai trò |
|---|---|
| `Controller` | Cây LKH, epoch, sinh khối đổi khóa khi join và leave |
| `MemberState`, `recover` | Client tự giải mã các khóa mới trên đường đi của mình |
| `allowed` | Bộ luật ABAC |
| `Channel`, `serve`, `Client` | Kênh TCP có xác thực và chống phát lại |

Multicast ở đây là mức logic: dữ liệu được mã hóa **một lần** bằng khóa gốc, rồi cùng một phong bì được gửi qua từng kết nối TCP.

## 2. Cây khóa LKH

Cây nhị phân có 8 lá, chiều cao h = 3. Nút gốc số 1 (tương ứng `K_0` trong slide), con của nút n là 2n và 2n+1, lá là 8 đến 15. Mỗi client giữ 4 khóa trên đường từ lá lên gốc. Ví dụ client 7 ở lá 15 giữ khóa của các nút 15, 7, 3, 1.

### Join

1. Xác thực client, chọn lá trống, tăng epoch.
2. Thay khóa của lá và mọi nút tổ tiên.
3. Với thành viên cũ, khóa mới của mỗi nút được mã hóa bằng khóa cũ của chính nút đó. Có tối đa h khối.
4. Thành viên mới nhận đường khóa mới qua khóa riêng, không nhận khóa cũ nào.

Kết quả: người mới không đọc được dữ liệu đã gửi trước đó.

### Leave

1. Xóa thành viên, tăng epoch, thay khóa từ lá lên gốc.
2. Khóa mới của mỗi nút được mã hóa bằng khóa hiện tại của từng nút con còn thành viên.

Client 7 rời nhóm đủ 8 người cần 5 khối:

| Khóa mới của nút | Mã hóa bằng khóa nút con |
|---|---|
| 7 | 14 |
| 3 | 6 và 7 (mới) |
| 1 | 2 và 3 (mới) |

Người đã rời không có khóa con nào ở khối đầu tiên nên không lần được tới khóa gốc mới.

### Số khối

Slide tính 2h = 6 khối. Bài này gửi 2h - 1 = 5 khối vì không cần gửi khối cho lá vừa rời. Số khối tăng theo O(log N): demo đo được 1, 3, 5, 7, 9 khối với nhóm 2, 4, 8, 16, 32 người. Số lượt gửi TCP vẫn tăng theo số thành viên.

### Về tên gọi

Rubric gọi join là Forward Secrecy và leave là Backward Secrecy. Nhiều tài liệu dùng hai tên này theo nghĩa ngược lại. Báo cáo dựa vào tính chất cụ thể: người mới không đọc được quá khứ, người đã rời không đọc được tương lai.

## 3. Mã hóa

- Dữ liệu và khối đổi khóa dùng AES-256-GCM với nonce ngẫu nhiên 96 bit.
- Phần header (loại, epoch, số nút, phiên bản khóa) được xác thực kèm. Sửa header hoặc bản mã đều làm giải mã thất bại.
- Client chỉ áp dụng bộ khóa mới khi đã tới được khóa gốc của epoch đó. Thông báo cũ hoặc nhảy epoch bị từ chối.
- Khi kết nối, server gửi thử thách ngẫu nhiên, client trả HMAC-SHA256 bằng khóa riêng. Các gói sau đó có số thứ tự tăng dần để chống phát lại.

## 4. ABAC

Thông điệp chỉ được gửi khi thỏa mọi điều kiện:

| Thuộc tính | Điều kiện |
|---|---|
| Subject | Phiên đã xác thực, đang ở trong nhóm, vai trò `Publisher` |
| Action | `publish` |
| Time | Giờ của server từ 08:00:00 đến 18:00:00 |

Vai trò và giờ do server giữ. Client tự khai `role` hoặc `time` trong yêu cầu cũng không có tác dụng. Demo cố định giờ server là 12:00 để chạy được mọi lúc, còn `serve()` mặc định dùng đồng hồ thật.

## 5. Danh sách kiểm chứng

| Yêu cầu | Kết quả trong demo |
|---|---|
| Người mới không giải mã được dữ liệu cũ | `InvalidTag` khi thử trực tiếp với khóa gốc mới |
| Người đã rời không giải mã được dữ liệu mới | Giữ mọi khóa cũ vẫn không khôi phục được khóa mới, `InvalidTag` |
| Thành viên còn lại đọc được | Cả 7 client giải mã thành công |
| ABAC | Từ chối giả vai trò, người đã rời, hành động lạ; đúng ở biên 08:00 và 18:00 |
| Toàn vẹn | Từ chối bản mã sửa, header sửa, epoch cũ |

## 6. Giới hạn

- Key Server là điểm lỗi đơn, trạng thái chỉ nằm trong RAM. Khóa riêng của client được cấp sẵn.
- Client chậm có thể làm chậm cả nhóm vì server gửi tuần tự để giữ đúng thứ tự.
- Khóa nhóm chứng minh người gửi thuộc nhóm, không chứng minh là ai. Người đã đọc dữ liệu vẫn giữ được bản rõ.
