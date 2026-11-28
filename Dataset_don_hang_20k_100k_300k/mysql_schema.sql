-- Run in MySQL 8.x. Use the same DB/table definition for every experiment.
CREATE DATABASE IF NOT EXISTS dbms_index_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE dbms_index_lab;
DROP TABLE IF EXISTS orders;
CREATE TABLE orders (
  order_id BIGINT NOT NULL,
  customer_id INT NOT NULL,
  status VARCHAR(16) NOT NULL,
  region VARCHAR(24) NOT NULL,
  created_at DATETIME NOT NULL COMMENT 'UTC; imported from generator',
  total_amount BIGINT NOT NULL COMMENT 'VND, integer',
  item_count TINYINT UNSIGNED NOT NULL,
  payment_method VARCHAR(16) NOT NULL,
  shipping_address VARCHAR(100) NOT NULL,
  note VARCHAR(40) NOT NULL,
  PRIMARY KEY (order_id)
) ENGINE=InnoDB;
-- Import orders_N.csv after CREATE TABLE, for example using Workbench Table Data Import Wizard.
-- If LOCAL INFILE is explicitly enabled in your environment:
-- LOAD DATA LOCAL INFILE 'C:/absolute/path/orders_20000.csv'
-- INTO TABLE orders CHARACTER SET utf8mb4
-- FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
-- LINES TERMINATED BY '\n' IGNORE 1 LINES
-- (order_id, customer_id, status, region, created_at, total_amount,
--  item_count, payment_method, shipping_address, note);
SELECT COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS unique_orders FROM orders;
