# Báo cáo thiết kế: Mô phỏng bầu chọn leader bằng thuật toán Bully

## 1. Mục tiêu và kiến trúc

Chương trình mô phỏng 5 nút P1 đến P5. Mỗi nút là một process hệ điều hành riêng, có PID, bộ nhớ và cổng TCP riêng. Các nút chỉ trao đổi qua socket trên `127.0.0.1`, mỗi thông điệp là một dòng JSON. Leader ban đầu là P5, nút có ID lớn nhất.

| Thành phần | Vai trò |
|---|---|
| `Node` | Máy trạng thái Bully trong mỗi process: nhận thông điệp, gửi heartbeat, phát hiện lỗi, bầu chọn |
| `Cluster` | Process cha: tạo 5 nút, kill hoặc khởi động lại nút, gom trace, kiểm tra kết quả |
| Hàng đợi sự kiện | Chỉ chở dòng trace về process cha, không tham gia giao thức |

Trong mỗi nút, một thread nhận kết nối, một thread gửi heartbeat và một thread kiểm tra thời gian chờ. Lượt bầu chọn chạy ở thread riêng, nhờ vậy nút vẫn trả `OK` được trong khi đang chờ các nút cao hơn.

## 2. Giao thức

| Thông điệp | Hướng gửi | Ý nghĩa |
|---|---|---|
| `HEARTBEAT` | Leader đến mọi nút, mỗi 0,1 giây | Leader còn sống |
| `ELECTION` | Nút khởi xướng đến các nút có ID lớn hơn | Bắt đầu bầu chọn |
| `OK` | Nút cao hơn trả lời nút thấp hơn | Nút thấp dừng tranh cử |
| `COORDINATOR` | Leader mới đến các nút thấp hơn | Công bố kết quả |

1. Nút không nhận heartbeat trong thời gian chờ thì xóa leader cũ và bắt đầu bầu chọn.
2. Nút gửi `ELECTION` tới mọi nút có ID lớn hơn. Nút nhận trả `OK` rồi tự mở lượt bầu của mình.
3. Không ai trả lời thì nút tự nhận làm leader và gửi `COORDINATOR`.
4. Có `OK` thì nút chờ `COORDINATOR` tối đa 2 giây. Hết hạn thì bầu lại từ đầu.

P2 có thời gian chờ ngắn nhất (0,7 giây) nên thường phát hiện lỗi trước, giống trace mẫu trong slide. Kết quả không phụ thuộc vào việc nút nào phát hiện trước.

## 3. Tính đúng đắn

**An toàn.** Một nút chỉ nhận làm leader khi không nút nào có ID lớn hơn trả lời. Khi P5 đã chết, chỉ P4 thỏa điều kiện này. Nút nhận heartbeat hoặc `COORDINATOR` từ ID thấp hơn mình sẽ không chấp nhận mà mở lượt bầu mới.

**Tiến triển.** Mọi thao tác mạng và thời gian chờ đều có giới hạn, nên lượt bầu không bị treo vì một nút đã chết. Nút sống có ID lớn nhất cuối cùng sẽ không nhận được `OK` nào và công bố kết quả.

## 4. Độ phức tạp thông điệp

Gọi n là số nút, leader cũ đã sập.

| Trường hợp | Số thông điệp bầu chọn | Với n = 5 |
|---|---|---|
| Tốt nhất: nút n-1 phát hiện trước | 1 `ELECTION` tới leader cũ và n-2 `COORDINATOR`, tức O(n) | 1 + 3 = 4 |
| Xấu nhất: nút 1 phát hiện trước, mọi nút lần lượt bầu | n(n-1)/2 `ELECTION`, (n-1)(n-2)/2 `OK`, n-2 `COORDINATOR`, tức O(n²) | 10 + 6 + 3 = 19 |
| Vận hành bình thường | n-1 `HEARTBEAT` mỗi chu kỳ | 4 |

Bảng tính theo thuật toán gốc. Trong mã, `HEARTBEAT` và `COORDINATOR` có thêm phản hồi `ACK` để bên gửi biết kết nối đã được xử lý.

Thuật toán Ring dùng khoảng 2n thông điệp cho một lượt bầu nhưng phải đi hết vòng. Bully tốn nhiều thông điệp hơn ở trường hợp xấu, đổi lại hội tụ nhanh khi nút ID cao còn sống.

## 5. Các trường hợp biên

| Trường hợp | Cách xử lý | Bằng chứng |
|---|---|---|
| Leader mới cũng sập | Các nút còn lại bầu tiếp, P3 lên thay | Kịch bản 2 |
| P5 khởi động lại | P5 tự bầu và giành lại vai trò leader | Kịch bản 3 |
| Nhiều nút phát hiện lỗi cùng lúc | Khóa và cờ `election_running` chỉ cho mỗi nút một lượt bầu | `Node.start_election` |
| Nút cao trả `OK` rồi chết | Hết hạn chờ `COORDINATOR` thì bầu lại | `Node._election` |
| Chỉ còn một nút | P1 tự làm leader | `test_lone_survivor_becomes_leader` |
| Thông điệp hỏng | Bỏ qua, nút vẫn phục vụ | `test_malformed_message_does_not_stop_node` |

## 6. Giới hạn

- Mô hình lỗi là crash-stop. Chương trình không xử lý nút gian lận (Byzantine).
- Phát hiện lỗi dựa vào thời gian chờ nên mạng chậm có thể gây nghi ngờ nhầm. Nếu mạng bị chia cắt, mỗi phía có thể có một leader (split-brain). Hệ thống thực tế thường dùng Raft hoặc Paxos với quá bán số phiếu.
- Danh sách nút và ID được cấp cố định từ đầu.
