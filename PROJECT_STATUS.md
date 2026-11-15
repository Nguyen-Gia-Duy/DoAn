# Trạng thái PAD FaceAttend

## Mô hình và nguồn

- Mô hình: MiniFASNetV2 + MiniFASNetV1SE, Silent-Face-Anti-Spoofing.
- Upstream: `minivision-ai/Silent-Face-Anti-Spoofing`, commit
  `b6d5f04ad78778917853b25c778acef6d5626d15`.
- Giấy phép upstream: Apache-2.0 (`LICENSE` tại commit nói trên).
- Checkpoint được tải từ thư mục `resources/anti_spoof_models/`; script tải
  cố định commit và xác thực SHA-256 trước khi thay file đích:
  - `2.7_80x80_MiniFASNetV2.pth`:
    `a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0`
  - `4_0_0_80x80_MiniFASNetV1SE.pth`:
    `84ee1d37d96894d5e82de5a57df044ef80a58be2b218b5ed7cdfd875ec2f5990`
- ONNX đã convert, không commit:
  - `2.7_80x80_MiniFASNetV2.onnx`:
    `90c1b175fcc0aa905cca74a90c341139c7c43e25f0b3ce9c5651be756cb51596`
  - `4_0_0_80x80_MiniFASNetV1SE.onnx`:
    `fa4a256f0ca09b88f36051e696d7fb1604fc1513daa8e597d056f57d98c331cd`

Tải checkpoint bằng:

```sh
backend/.venv/bin/python backend/scripts/download_pad_models.py
```

Để tạo lại ONNX, checkout upstream ở commit đã nêu, cài PyTorch và ONNX
converter dependencies trong môi trường chuyển đổi riêng, sau đó chạy:

```sh
backend/.venv/bin/python backend/scripts/convert_pad_models.py \
  --upstream-root /path/to/Silent-Face-Anti-Spoofing
```

Script strict-loads checkpoint, kiểm tra ONNX và đối chiếu kết quả PyTorch /
ONNX Runtime. Runtime sản phẩm chỉ cần ONNX Runtime. Các artifact trong
`backend/models/pad/` được ignore khỏi Git.

## Trạng thái triển khai và bằng chứng

- Đã tích hợp inference ONNX theo preprocessing từ implementation upstream:
  crop đa tỉ lệ 2.7/4, resize bilinear 80x80, BGR/CHW, float32 giữ range
  0–255; tổng hợp softmax theo quy tắc class 1 là live của nguồn.
- Trên môi trường macOS ARM64 / Python 3.12.15 / ONNX Runtime 1.19.2,
  runtime báo cả `CPUExecutionProvider` và `CoreMLExecutionProvider`.
- Đã chạy inference thực với hai ONNX weights; output có ba xác suất hữu hạn,
  tổng bằng 1. Đã kiểm tra parity khi convert từ checkpoint PyTorch.
- Smoke test thêm trên ảnh demo upstream `image_T1.jpg`, `image_F1.jpg`,
  `image_F2.jpg`: lần lượt dự đoán live, spoof, spoof. Đây chỉ là ví dụ demo
  từ cùng nguồn upstream, không phải đánh giá độc lập hay chỉ số hiệu quả.
- Trạng thái `evaluation_status` vẫn là `not_evaluated`. Model nạp và chạy
  được không chứng minh độ chính xác hoặc khả năng chống giả mạo của dữ liệu
  triển khai.
- Đăng ký và cả hai lượt điểm danh yêu cầu challenge ngắn hạn, dùng một lần,
  ràng buộc user/purpose/session/round; máy chủ lấy thứ tự hành động từ DB,
  kiểm tra pose và chạy PAD riêng trên mỗi frame. Thiếu/lỗi model thì từ chối.
- Fourier không được dùng để cấp phép. Challenge nhiều tư thế không được xem
  là bảo đảm chống replay video tinh vi hoặc giả mạo thiết bị camera.
- `face_challenges` được thêm bởi migration `0005_face_challenges`. Trước khi
  áp dụng, DB được dump và khôi phục thử vào schema MySQL scratch riêng:
  25 đối tượng và số hàng từng bảng khớp. Bản backup lưu ngoài Git tại
  `~/.copilot/session-state/f2084e78-a784-4611-9fdb-ff1abe108b84/files/database-backups/faceattend-before-pad-challenge-20261102.sql`,
  SHA-256
  `5c3c474a16a9e2bcfefade7c975eb6be24f88484c353803304530f7cea4e864d`.
  Migration đã chạy thành công; `alembic current` là
  `0005_face_challenges (head)` và `/api/health` báo schema challenge/PAD
  sẵn sàng. Migration chỉ tạo bảng challenge, không cập nhật hay xóa các
  bản ghi tài khoản, khuôn mặt, lớp học hoặc điểm danh.
- Chưa có thử nghiệm camera thật, ảnh in hoặc video replay; chưa có báo cáo
  APCER/BPCER hoặc đánh giá trên tập dữ liệu độc lập.

## Kịch bản kiểm tra thực địa cần người vận hành

1. Mở ứng dụng hiện tại trên cổng 8000; xác nhận health trả
   `face_challenge=ready` và `evaluation_status=not_evaluated`.
2. Đăng ký khuôn mặt bằng camera thật; làm đủ ba tư thế theo thứ tự ngẫu nhiên
   hiển thị. Xác nhận server chỉ lưu sau khi hoàn tất và challenge không dùng
   lại được.
3. Trong cửa sổ CHECK_IN rồi CHECK_OUT tương ứng, thực hiện điểm danh qua
   challenge mới cho từng lượt; xác nhận cửa sổ do server quyết định và không
   thể dùng lại challenge hoặc dùng challenge khác phiên/lượt/tài khoản.
4. Thử lần lượt ảnh in và video phát lại trên màn hình, ghi nhận mã lỗi/API,
   log và kết quả thủ công. Dừng thử nếu ứng dụng báo lỗi hoặc ghi nhận sai;
   các thử nghiệm này chưa được thực hiện trong lượt triển khai này.

## Tiến độ Quản lý đào tạo và sidebar (2026-11-08)

- Các thay đổi đang có trong worktree đã bổ sung quan hệ nhiều-nhiều môn học –
  khoa, bộ lọc phụ thuộc khoa–môn–giảng viên trong form thêm/sửa lớp học phần,
  và kiểm tra ràng buộc môn/khoa/giảng viên ở backend khi tạo/cập nhật lớp.
- Danh sách lịch học đã có bộ lọc khoa, học kỳ, môn học và giảng viên ở giao
  diện. API `/schedules` nhận các bộ lọc tương ứng; tham số `lecturer_id` do
  quản trị viên chọn được hỗ trợ, còn yêu cầu từ giảng viên luôn bị giới hạn
  vào hồ sơ của chính người gọi.
- Backend tiếp tục kiểm tra phân quyền sửa lịch, thời gian/phòng hợp lệ và
  xung đột phòng/giảng viên. Không thay đổi quy tắc xếp lịch trong phần này.
- Header giữ chiều cao cố định; sidebar là phần tử trong vùng flex bên dưới
  header và nội dung trang cuộn riêng, tránh thay đổi vị trí theo chiều cao
  từng trang.
- Đã kiểm tra DB theo hướng chỉ đọc: `alembic_version` là
  `0006_department_subjects`; cả `department_subjects` và `face_challenges`
  đều tồn tại. Không chạy migration hoặc thay đổi dữ liệu DB trong lượt này.
- Kiểm thử backend mục tiêu: 3 passed, bao gồm quan hệ lớp học phần, giới hạn
  bộ lọc lịch theo vai trò và từ chối trùng phòng/giảng viên.
- `npm run lint`, `npm run build` và `git diff --check` đều thành công. Build
  còn cảnh báo cấu hình `__dirname` của Vite và chunk JavaScript lớn hơn 500 kB.
- Không khởi động lại ứng dụng hoặc thay đổi cổng 8000; chưa kiểm thử tương tác
  trực tiếp trên trình duyệt.
