# Bài tập Chương 11: RESTful Order Management & OpenAPI Simulator

## Thông tin chung

| Mục | Nội dung |
|---|---|
| **Trường** | Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh |
| **Học phần** | INT1405 Hệ thống Phân tán |
| **Mã sinh viên** | N23DCCN042 |
| **Họ tên** | Trương Phan Nhân |
| **Email trường** | n23dccn042@student.ptithcm.edu.vn |

## Mô tả bài tập (thuộc Chương 11)

- **Ngôn ngữ / công nghệ:** Python (Flask/FastAPI), Java (Spring Boot), or Go (Gin)
- **Yêu cầu:** Richardson Level 2+ REST service (/api/v1/orders) with HTTP status codes, HATEOAS _links, JWT auth, and OpenAPI 3.0 YAML.
- **Sản phẩm:** REST service code, OpenAPI 3.0 YAML spec, HTTP execution trace log.

Yêu cầu chi tiết trong slide bài giảng:

1. Implement resource URIs (`/api/v1/orders`) mapping standard HTTP verbs (GET, POST, PUT, DELETE).
2. Enforce HTTP status codes (200 OK, 201 Created, 400 Bad Request, 404 Not Found, 409 Conflict).
3. Implement JWT-based Bearer Token authentication filter.
4. Include HATEOAS `_links` in response payloads for order state transitions (Pay, Cancel, Ship).
5. Export valid OpenAPI 3.0 YAML specification file.

| Tiêu chí chấm | Tỉ lệ | Phần đáp ứng |
|---|---:|---|
| RESTful Resource Design & HTTP Verb Semantics: Maps GET, POST, PUT, DELETE on /api/v1/orders with proper 2xx/4xx status codes | 35% | `collection`, `resource` trong `order_service.py` |
| HATEOAS Hypermedia Links & State Transitions: Embeds _links in responses for valid order transitions (Pay, Cancel, Ship) | 25% | `TRANSITIONS`, `representation`, `transition` |
| JWT Authentication Filter & Error Handling: Validates Bearer JWT tokens and enforces 401/409 conflict handling | 25% | `verify_token`, `authenticate` |
| OpenAPI 3.0 Contract Specification & Documentation: Exports valid OpenAPI 3.0 YAML contract and clear API documentation | 15% | [openapi.yaml](openapi.yaml) và README này |

## Kiến trúc

```mermaid
stateDiagram-v2
    [*] --> PENDING: POST /orders
    PENDING --> PAID: pay
    PENDING --> CANCELLED: cancel
    PAID --> SHIPPED: ship
    PAID --> CANCELLED: cancel
    PENDING --> [*]: DELETE
    CANCELLED --> [*]: DELETE
```

| URI | Phương thức | Kết quả |
|---|---|---|
| `/api/v1/orders` | GET, POST | Danh sách (200), tạo đơn (201 kèm `Location`) |
| `/api/v1/orders/{id}` | GET, PUT, DELETE | Xem, thay thế đơn PENDING, xóa đơn PENDING hoặc CANCELLED |
| `/api/v1/orders/{id}/pay` | POST | PENDING sang PAID |
| `/api/v1/orders/{id}/ship` | POST | PAID sang SHIPPED |
| `/api/v1/orders/{id}/cancel` | POST | PENDING hoặc PAID sang CANCELLED |
| `/openapi.yaml` | GET | Đặc tả OpenAPI, không cần token |

Lỗi trả về: 400 dữ liệu sai, 401 thiếu hoặc sai JWT, 404 không tìm thấy, 405 sai phương thức, 409 sai trạng thái. `_links` chỉ chứa các thao tác hợp lệ ở trạng thái hiện tại. Đơn hàng lưu trong RAM nên mất khi tắt server.

## Cài đặt

Cần Python 3.10 trở lên và hai thư viện Flask, PyYAML. Chạy từ thư mục gốc của repo:

```bash
cd chuong-11-restful-orders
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

Demo tự mở server ở cổng trống, gọi HTTP thật và ghi `execution_trace.log`.

Chạy server để tự thử (macOS hoặc Linux):

```bash
export ORDER_JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export TOKEN="$(python3 order_service.py --token student)"
python3 order_service.py &
curl -i -X POST http://127.0.0.1:5000/api/v1/orders \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"customer":"Alice","items":[{"product":"Book","quantity":2,"unit_price_cents":1250}]}'
```

Xuất lại đặc tả: `python3 order_service.py --export-openapi`.

## Ảnh chụp màn hình

**Chạy demo**

![Chạy demo](images/terminal.png)

**Chạy kiểm thử**

![Chạy kiểm thử](images/tests.png)

## Các tệp

| Tệp | Nội dung |
|---|---|
| `order_service.py` | Dịch vụ REST, JWT, HATEOAS và sinh OpenAPI |
| `openapi.yaml` | Đặc tả OpenAPI 3.0.3 |
| `run_demo.py` | Demo HTTP có kiểm tra kết quả |
| `test_orders.py` | Kiểm thử tự động |
| `requirements.txt` | Thư viện cần cài |
| `execution_trace.log` | Kết quả chạy |
