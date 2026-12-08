# FreshRSS trên Oracle: xem video đối thủ theo ngách

FreshRSS đọc feed Atom mà intel tự dựng từ dữ liệu đã thu (`python3 -m intel feeds`). Không đăng ký RSS kênh YouTube trực tiếp.

## Cài (một lần, cần sudo)

1. `sudo apt install nginx php8.3-fpm php8.3-sqlite3 php8.3-curl php8.3-xml php8.3-mbstring php8.3-intl php8.3-zip php8.3-gmp`
2. Tải bản phát hành FreshRSS (tarball trên GitHub) và giải nén vào `/var/www/FreshRSS`; `chown -R www-data:www-data /var/www/FreshRSS/data`.
3. Gỡ site mặc định: `sudo rm /etc/nginx/sites-enabled/default`.
4. Chép `nginx-freshrss.conf` vào `/etc/nginx/sites-available/freshrss`, link sang `sites-enabled`, `sudo nginx -t && sudo systemctl reload nginx`.
   Máy chỉ nghe `127.0.0.1:8080`, không mở cổng ra ngoài.
5. Mở `http://127.0.0.1:8080` qua đường hầm (dưới), làm theo trình cài web, tạo user `po`.
6. Chép `freshrss-refresh.{service,timer}` vào `/etc/systemd/system/`, `sudo systemctl enable --now freshrss-refresh.timer`.
7. Feed intel: `sudo install -d -o intel -g intel -m 755 /srv/intel-feeds`, chép `../intel-feeds.{service,timer}` vào
   `/etc/systemd/system/`, `sudo systemctl enable --now intel-feeds.timer`.

## Dùng

Từ Mac, mở đường hầm rồi vào `http://127.0.0.1:8080`:

    ssh -i ~/.ssh/oracle_vieneu -N -L 8080:127.0.0.1:8080 ubuntu@<IP>

Đăng ký feed trong FreshRSS (mỗi kênh một feed, nên để mỗi feed một danh mục):
`http://127.0.0.1:8080/intel-feeds/<kenh>.xml` với `<kenh>` là `fs`, `bud`, `vsd`, `cl`, `mim`, `ck`.

Mỗi feed: video 7 ngày của đối thủ đang theo dõi, đã qua deny-list, tối đa 60 mục, xếp theo r bứt phá rồi view/ngày.
Tiêu đề có `[×r]` khi video vượt nền của chính kênh đó. Feed cập nhật mỗi 3 giờ (phút :45).
