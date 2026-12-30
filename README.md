# INT1405 - Bài tập giữa kỳ Hệ thống Phân tán

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Danh sách bài tập

| Chương | Bài tập | Thư mục |
|---|---|---|
| 4 | Distributed Leader Election Simulator | [chuong-04-leader-election](chuong-04-leader-election/) |
| 5 | Two-Phase Commit (2PC) Simulator | [chuong-05-two-phase-commit](chuong-05-two-phase-commit/) |
| 8 | Distributed Gossip & Quorum KV Store Simulator | [chuong-08-gossip-quorum](chuong-08-gossip-quorum/) |
| 9 | Secure RPC & KDC Authentication Proxy Simulator | [chuong-09-secure-rpc-kdc](chuong-09-secure-rpc-kdc/) |
| 10 | Secure Group Multicast & ABAC Policy Simulator | [chuong-10-secure-multicast](chuong-10-secure-multicast/) |
| 11 | RESTful Order Management & OpenAPI Simulator | [chuong-11-restful-orders](chuong-11-restful-orders/) |

Mỗi thư mục có README riêng gồm mô tả bài tập, cách cài đặt, cách chạy và ảnh chụp màn hình.

## Quá trình thực hiện

Một phần bài tập được phát triển từ repo cá nhân của em trong học kỳ (tài khoản `NhanTr`, từ tháng 10/2026): [Distributed-Systems-Week-Assignment](https://github.com/NhanTr/Distributed-Systems-Week-Assignment). Repo này là bản hoàn thiện để nộp.

## Cài đặt

Cần Python 3.10 trở lên. Chương 4, 5, 8 không cần thêm thư viện. Chương 9, 10 cần `cryptography`; chương 11 cần Flask và PyYAML.

```bash
git clone https://github.com/n23dccn042-ctrl/INT1405-Giua-Ky.git
cd INT1405-Giua-Ky
python3 --version
```

Sau đó làm theo mục **Cài đặt** và **Cách chạy** trong README của từng chương.
