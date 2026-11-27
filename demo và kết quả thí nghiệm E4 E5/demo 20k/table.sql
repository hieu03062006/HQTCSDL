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
