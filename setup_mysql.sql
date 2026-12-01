CREATE DATABASE IF NOT EXISTS bloodloop_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'bloodloop_user'@'localhost' IDENTIFIED BY 'replace-with-a-long-random-password';
GRANT ALL PRIVILEGES ON bloodloop_db.* TO 'bloodloop_user'@'localhost';
FLUSH PRIVILEGES;
