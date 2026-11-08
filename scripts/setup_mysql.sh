#!/bin/bash
# =====================================================================
# FACEATTEND ENTERPRISE - SCRIPT KHỞI TẠO CƠ SỞ DỮ LIỆU MYSQL CÀI MỚI
# Kiểm tra an toàn: Từ chối nếu database đã có bảng hiện hữu.
# =====================================================================

set -e

MYSQL_USER=${1:-"root"}
MYSQL_HOST=${2:-"localhost"}
MYSQL_PORT=${3:-"3306"}
MYSQL_DATABASE=${4:-"faceattend"}

echo "=== KHỞI TẠO DATABASE MYSQL CHO CÀI ĐẶT MỚI ==="
echo "Target: $MYSQL_USER@$MYSQL_HOST:$MYSQL_PORT/$MYSQL_DATABASE"

read -s -p "Nhập mật khẩu MySQL cho user '$MYSQL_USER': " MYSQL_PASSWORD
echo ""

MYSQL_CMD="mysql -u$MYSQL_USER -h$MYSQL_HOST -P$MYSQL_PORT -p$MYSQL_PASSWORD"

# 1. Tạo database nếu chưa tồn tại
$MYSQL_CMD -e "CREATE DATABASE IF NOT EXISTS \`$MYSQL_DATABASE\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

# 2. Kiểm tra số lượng bảng hiện có trong database
TABLE_COUNT=$($MYSQL_CMD -N -B -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = '$MYSQL_DATABASE';")

if [ "$TABLE_COUNT" -gt 0 ]; then
    echo "❌ LỖI AN TOÀN: Database '$MYSQL_DATABASE' đã có $TABLE_COUNT bảng hiện hữu!"
    echo "Script cài mới này từ chối thực thi trên database đã có dữ liệu để chống ghi đè hoặc làm hỏng dữ liệu hiện có."
    echo "Nếu muốn nâng cấp database hiện tại, hãy sử dụng Alembic migration: alembic upgrade head."
    exit 1
fi

echo "Database '$MYSQL_DATABASE' hợp lệ (chưa có bảng nào)."
echo "Đang nạp cấu trúc 22 bảng chuẩn hóa..."
$MYSQL_CMD "$MYSQL_DATABASE" < database/faceattend_schema.sql

echo "Đang nạp dữ liệu mẫu seed data ban đầu..."
$MYSQL_CMD "$MYSQL_DATABASE" < database/seed_data.sql

echo "✅ Cài mới database '$MYSQL_DATABASE' thành công trọn vẹn 22 bảng và dữ liệu mẫu!"
