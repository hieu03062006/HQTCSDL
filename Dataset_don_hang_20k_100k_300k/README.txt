Bộ đơn hàng giả lập phục vụ so sánh MongoDB và MySQL/InnoDB
Mỗi thư mục là một bộ dữ liệu hoàn chỉnh. Chọn một quy mô cho mỗi lần import. Bộ nhỏ nằm trọn ở đầu bộ lớn nên không cộng dồn ba thư mục.
Người 2 dùng orders_N.mongo.jsonl với mongoimport (mỗi dòng một document). Người 3 dùng orders_N.csv với MySQL (UTF-8, có dòng tiêu đề). Script mysql_schema.sql gốc của nhóm sẽ tạo lại bảng orders, chỉ dùng trong database thực nghiệm.
Seed 20261122, mã khách hàng từ 1 đến 50000, thời gian UTC, tiền VND số nguyên. _id tương ứng order_id.
File kiem_tra_du_lieu.json ghi thống kê nguồn để đối chiếu sau import. Đã kiểm tra từng trường giữa CSV và JSONL, ID liên tiếp và tiền tố của cả hai định dạng.
Để sinh lại ví dụ 100.000 đơn: python generate_orders.py --count 100000 --seed 20261122 --customers 50000 --out 100000
