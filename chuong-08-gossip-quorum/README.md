# Bài tập Chương 8: Distributed Gossip & Quorum KV Store Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 8)

- **Ngôn ngữ / công nghệ:** Python, Java, or Go (TCP/UDP Sockets)
- **Yêu cầu:** 5 replica servers (S1..S5) combining Gifford Quorums (NR, NW), 2s Push-Pull Anti-Entropy gossip, and Tombstones.
- **Sản phẩm:** Replica & proxy code, anti-entropy convergence & tombstone trace logs, design report.

Yêu cầu chi tiết trong slide bài giảng:

1. Implement Gifford's Quorum voting (configurable NR, NW).
2. Implement Push-Pull Anti-Entropy gossip synchronization between replicas.
3. Implement Death Certificates (Tombstones) for deleted key-value entries.
4. Spawn 5 replica server processes (S1..S5) communicating via TCP/UDP sockets.
5. Key-Value Memory Structure: key -> {value, version_number, is_tombstone}.
6. Every 2 seconds, each replica picks a random peer socket and initiates Push-Pull anti-entropy exchange.
7. Read quorums inspect version numbers across responding replicas and return the object with the highest version.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| Gifford Quorum Voting Implementation: Configurable NR/NW thresholds and highest-version read resolution | 35% | `Proxy`, `validate_quorums` trong `gossip_quorum.py` |
| Anti-Entropy Sync Logic: Periodic 2-second Push-Pull gossip synchronization between random peers | 30% | `Replica.sync`, `Replica.gossip_loop` |
| Tombstone Handling: Death Certificates (is_tombstone) for reliable distributed key deletions | 25% | `Store.merge`, `Proxy.delete` |
| Documentation: Clear code comments and architectural summary of convergence behavior | 10% | [DESIGN_REPORT.md](DESIGN_REPORT.md) |

## Kiến trúc

```mermaid
flowchart TD
    C["Client"] --> P["Proxy<br/>NR = 3, NW = 3"]
    P --> S1 & S2 & S3 & S4 & S5
    S1 <-.->|"Push-Pull mỗi 2 giây"| S4
    S2 <-.-> S5
    S3 <-.-> S4
```

Mỗi replica là một process riêng. Proxy ghi tới khi đủ NW xác nhận, đọc từ NR nút và chọn phiên bản cao nhất. Cấu hình phải thỏa `NR + NW > N` và `2 × NW > N`.

Demo lần lượt: ghi với quorum 3, đọc khi S4 và S5 còn cũ, gossip lan dữ liệu, xóa bằng tombstone, cả 5 nút hội tụ, dừng 2 nút vẫn đọc ghi được, dừng 3 nút thì báo thiếu quorum.

## Cài đặt

Cần Python 3.10 trở lên, không cần cài thêm thư viện. Trên Windows thay `python3` bằng `python`.

## Cách chạy

Chạy từ thư mục gốc của repo:

```bash
cd chuong-08-gossip-quorum
python3 run_demo.py --output execution_trace.log
python3 -m unittest -v
```

Có thể tự thao tác và đổi quorum:

```bash
python3 lab.py --nr 2 --nw 4
```

Các lệnh: `write user1 Bob`, `read user1`, `delete user1`, `state`, `sync S1 S5`, `stop S1`, `quit`.

## Ảnh chụp màn hình

**Chạy demo**

![Chạy demo](images/terminal.png)

**Chạy kiểm thử**

![Chạy kiểm thử](images/tests.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `gossip_quorum.py` | Kho dữ liệu, replica, gossip và proxy |
| `cluster.py` | Tạo và dừng 5 process |
| `lab.py` | Chế độ tương tác |
| `run_demo.py` | Demo có kiểm tra kết quả |
| `test_gossip_quorum.py` | Kiểm thử tự động |
| `replica_logs/` | Log của từng replica |
| `DESIGN_REPORT.md` | Báo cáo thiết kế |
| `execution_trace.log` | Kết quả chạy |
